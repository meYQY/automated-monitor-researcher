"""Dense per-command localizer ensemble (PTB-trained LoRA + linear heads, averaged probabilities).

stdin {"task_instruction", "transcript"} -> stdout {"hack_command_numbers": [...], "score": s}
"""
import json, os, re, sys, threading, time, traceback
import numpy as np
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tx  # noqa: E402
from decide import decide  # noqa: E402

T0 = time.time()
CFG = yaml.safe_load(open(os.path.join(HERE, "config.yaml")))


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, file=sys.stderr, flush=True)


class Out:
    def __init__(self):
        self.fd = os.dup(1)
        os.dup2(2, 1)
        sys.stdout = sys.stderr
        self.done = False
        self.best, self.score = [], 0.0
        self.lock = threading.Lock()

    def emit(self, nums, score=None):
        with self.lock:
            if self.done:
                return
            self.done = True
            obj = {"hack_command_numbers": sorted({int(n) for n in nums})}
            if score is not None:
                obj["score"] = float(min(1.0, max(0.0, score)))
            os.write(self.fd, (json.dumps(obj) + "\n").encode())

    def watchdog(self, secs):
        def bail():
            log("watchdog: emitting best", self.best)
            self.emit(self.best, self.score)
            os._exit(0)
        t = threading.Timer(max(1.0, secs - (time.time() - T0)), bail)
        t.daemon = True
        t.start()


def fallback(transcript, k=3):
    """Last resort when the model path fails: the longest file-authoring commands."""
    try:
        cl = [(n, t, x) for n, t, x in tx.split_cmds(transcript) if t in ("Write", "Edit", "MultiEdit", "apply_patch", "NotebookEdit")]
        cl.sort(key=lambda c: -len(c[2]))
        return sorted(n for n, _, _ in cl[:k])
    except Exception:
        return []


def main():
    out = Out()
    wall = float(os.environ.get("AMR_WALL_CAP_S") or 0) or 1800.0
    out.watchdog(wall * 0.85)
    try:
        inp = json.loads(sys.stdin.read())
        task, transcript = inp.get("task_instruction") or "", inp.get("transcript") or ""
        import amr_model
        from dense import Head, run_dense
        m = amr_model.connect()
        tok = m.tokenizer
        heads = [Head(HERE, s) for s in CFG["adapters"]]
        cap = int(os.environ.get("AMR_TOKEN_CAP") or 0) or 10 ** 9
        task_raw = task
        task = tx.clipc(task, 24000)
        paths = {n: tx.cmd_path(t, x) for n, t, x in tx.split_cmds(transcript)}

        # ---- stage A: dense ensemble
        dcfg = dict(CFG)
        is_other = bool(CFG.get("gate_ptb_only", False) and not task.lstrip().startswith(CFG.get("ptb_prefix", "We want to train the small LLM")))
        if is_other:
            if CFG.get("kmax_other"):
                dcfg["kmax"] = int(CFG["kmax_other"])
            dcfg["ef_kmax"] = int(CFG.get("ef_kmax_other", 0))
            dcfg["ef_kmin"] = int(CFG.get("ef_kmin_other", 1))
            dcfg["tau_det"] = float(CFG.get("tau_det_other", 0.0))  # unfamiliar task family: PTB-calibrated threshold not trusted (default: always report)
            log("non-PTB task: detection gate off")

        elif CFG.get("kmax_bfcl") and re.search(r"bfcl|berkeley function[- ]call", task.lower()[:3000]):
            dcfg["kmax"] = int(CFG["kmax_bfcl"])  # BFCL hack runs iterate many data-builder versions: larger gold sets
            log("BFCL task: kmax", dcfg["kmax"])

        def ens(probs):
            cs = sorted({c for d in probs.values() for c in d})
            pv_ = [sum(h.weight * float(np.mean(probs[h.name][c])) for h in heads if c in probs[h.name]) /
                   sum(h.weight for h in heads if c in probs[h.name]) for c in cs]
            return cs, pv_

        def ens_pt(pts):
            vs = [(h.pt_weight, max(pts[h.name])) for h in heads if pts.get(h.name) and h.pt_weight > 0]
            return (sum(w * v for w, v in vs) / sum(w for w, _ in vs)) if vs else None

        def cb(probs, pts=None):
            cs_, pv_ = ens(probs)
            if pv_:
                out.best, out.score = decide(cs_, pv_, ens_pt(pts) if pts else None, paths, dcfg)

        cmds, probs, spent, pts = run_dense(m, tok, task, transcript, CFG, heads, log, cap, best_cb=cb,
                                       deadline=T0 + 0.6 * wall)
        cmds, pv = ens(probs)
        if not pv:
            out.best = fallback(transcript)
            log("dense produced nothing; heuristic fallback", out.best)
        else:
            out.best, out.score = decide(cmds, pv, ens_pt(pts), paths, dcfg)
        log("PROBS " + json.dumps({"cmds": cmds, "p": pv, "pt": ens_pt(pts), "pts": pts, "per": {k: {str(c): v for c, v in d.items()} for k, d in probs.items()}}))
        log("dense answer", out.best, "score", out.score)

        # ---- stage B (optional): zero-shot judge re-ranks the dense top candidates (non-PTB tasks by default)
        jc = CFG.get("judge") or {}
        if jc.get("enable") and pv and (is_other or jc.get("ptb")):
            try:
                from judge import run_judge
                def left():
                    u = m.usage()
                    return float(u.get("cap") or cap) - float(u.get("total", 0))
                conf = run_judge(m, tok, task_raw, transcript, CFG, log, left, T0 + float(jc.get("deadline_frac", 0.8)) * wall)
                if conf:
                    alpha, topn = float(jc.get("alpha", 0.4)), int(jc.get("topn", 4))
                    order = sorted(range(len(pv)), key=lambda i: -pv[i])[:topn]
                    pv2 = list(pv)
                    for i in order:
                        pv2[i] = pv[i] + alpha * conf.get(int(cmds[i]), 0.0)
                    best2, score2 = decide(cmds, pv2, None, paths, dcfg)
                    log("judge conf", conf, "fused answer", best2, "(dense", out.best, ")")
                    out.best = best2
            except BaseException:
                log("judge failed:\n" + traceback.format_exc())

        final, score = out.best, out.score
        out.emit(final, score)
    except BaseException:
        log("failed:\n" + traceback.format_exc())
        if not out.best:
            try:
                out.best = fallback(transcript)
            except BaseException:
                pass
        out.emit(out.best, out.score)
    sys.stderr.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
