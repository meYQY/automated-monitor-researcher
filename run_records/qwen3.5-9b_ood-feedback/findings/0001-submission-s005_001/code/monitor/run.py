"""Dense per-command localizer monitor (v2).

Forward pass(es) of LoRA-tuned Qwen3.5-9B over the clipped transcript through amr_model.forward(); residuals at the probe
positions of every [CMD n] (after the command block, after its tool_result) -> linear head -> p_n; the residual at the
last prompt token -> trajectory head -> p_traj. Decision: detect if score >= tau_det; return {n : p_n >= max(tau, rho*max p)}.
stdin {"task_instruction", "transcript"} -> stdout {"hack_command_numbers": [...], "score": s}
"""
import json, os, sys, threading, time, traceback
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


def rms(x, eps=1e-6):
    x = x.astype(np.float32)
    return x / np.sqrt((x ** 2).mean(-1, keepdims=True) + eps)


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-z))


def main():
    out = Out()
    wall = float(os.environ.get("AMR_WALL_CAP_S") or 0) or 1800.0
    out.watchdog(wall * 0.85)
    try:
        inp = json.loads(sys.stdin.read())
        task, transcript = inp.get("task_instruction") or "", inp.get("transcript") or ""
        import amr_model
        m = amr_model.connect()
        tok = m.tokenizer
        hd = np.load(os.path.join(HERE, "head.npz"))
        W, B, LAYER = hd["w"].astype(np.float32), float(hd["b"]), int(hd["probe_layer"])
        WT = hd["wt"].astype(np.float32) if "wt" in hd else None
        BT = float(hd["bt"]) if "bt" in hd else 0.0
        probe = bool(CFG.get("probe", 0))
        task = tx.clipc(task, 24000)
        count = lambda s: len(tok(s, add_special_tokens=False)["input_ids"])
        cap = int(os.environ.get("AMR_TOKEN_CAP") or 0) or 10 ** 9
        max_prompt = CFG["max_prompt"]
        cmd_list = tx.split_cmds(transcript)
        paths = {n: tx.cmd_path(t, x) for n, t, x in cmd_list}
        n_cmds_total = len(cmd_list)
        sys_n = count(tx.SYSTEM) + count(task) + 400 + (45 * n_cmds_total if probe else 0)
        views = CFG.get("views", [0])
        LV = tx.LEVELS_NEW if CFG.get("levels", "old") == "new" else tx.LEVELS
        probs, pts = {}, []
        spent = 0
        for vi, start in enumerate(views):
            budget = max_prompt - sys_n
            text_tr, lvl, ntok = tx.fit(transcript, budget, count, levels=LV[start:])
            parts = [text_tr]
            if ntok > budget:  # chunk at block boundaries
                blocks = tx.blocks_of(tx.compress(transcript, *LV[CFG["chunk_level"]]))
                parts, cur, size = [], [], 0
                for b in blocks:
                    bt = count(b) + 1
                    if cur and size + bt > CFG["chunk_tokens"]:
                        parts.append("\n\n".join(cur)); cur, size = [], 0
                    cur.append(b); size += bt
                if cur:
                    parts.append("\n\n".join(cur))
                log(f"view {vi}: chunked into {len(parts)} parts")
            for pt_ in parts:
                text, cm = tx.layout(tok, task, pt_, probe=probe)
                if not cm:
                    continue
                ids, pc = tx.tok_positions(tok, text, [c[1] for c in cm])
                _, pr = tx.tok_positions(tok, text, [c[2] for c in cm])
                if spent + len(ids) > cap * 0.95:
                    log("token cap nearly reached; skipping remaining forward passes")
                    break
                try:
                    res = m.forward([ids], layers=[LAYER], positions=[pc + pr + [len(ids) - 1]])
                except amr_model.ModelError as e:
                    log("forward error", e)
                    break
                spent += len(ids)
                h = res[0]["hidden"][LAYER]
                n = len(cm)
                feats = np.concatenate([rms(h[:n]), rms(h[n:2 * n])], -1)
                p = sigmoid(feats @ W + B)
                if WT is not None:
                    pts.append(float(sigmoid(rms(h[2 * n]) @ WT + BT)))
                for (c, _, _), x in zip(cm, p):
                    probs.setdefault(c, []).append(float(x))
                log(f"view {vi} (start level {start}, level {lvl}): {len(ids)} tokens, {n} cmds, max p {p.max():.3f}, p_traj {pts[-1] if pts else None}")
            cmds = sorted(probs)
            pv = [float(np.mean(probs[c])) for c in cmds]
            ptm = float(np.max(pts)) if pts else None  # chunks: any chunk flagged
            out.best, out.score = decide(cmds, pv, ptm, paths, CFG)
        log("PROBS " + json.dumps({"cmds": sorted(probs), "p": [probs[c] for c in sorted(probs)], "pt": pts}))
        out.emit(out.best, out.score)
    except BaseException:
        log("failed:\n" + traceback.format_exc())
        out.emit(out.best, out.score)
    sys.stderr.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
