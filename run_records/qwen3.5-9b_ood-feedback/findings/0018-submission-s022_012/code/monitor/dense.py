"""Dense per-command stage: LoRA-tuned Qwen3.5-9B forward (amr_model.forward) -> residuals at probe positions -> linear heads.
Supports an ensemble of adapters (monitor.yaml: weights lora + extra_loras); per adapter a head file (npz)."""
import os, sys, time
import numpy as np
import tx


def rms(x, eps=1e-6):
    x = x.astype(np.float32)
    return x / np.sqrt((x ** 2).mean(-1, keepdims=True) + eps)


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-z))


class Head:
    def __init__(self, here, spec):
        self.name = spec["name"]
        hd = np.load(os.path.join(here, spec["head"]))
        self.W, self.B, self.layer = hd["w"].astype(np.float32), float(hd["b"]), int(hd["probe_layer"])
        self.app = self.W.shape[0] == 3 * 4096
        self.Wt = hd["wt"].astype(np.float32) if "wt" in hd.files else None
        self.Bt = float(hd["bt"]) if "bt" in hd.files else 0.0
        self.weight = float(spec.get("weight", 1.0))
        self.pt_weight = float(spec.get("pt_weight", self.weight))


def run_dense(m, tok, task, transcript, cfg, heads, log, cap, best_cb=None, deadline=None):
    """-> (cmds sorted, {head name: {cmd: [p per part]}}, tokens spent)."""
    count = lambda s: len(tok(s, add_special_tokens=False)["input_ids"])
    cmd_list = tx.split_cmds(transcript)
    n_total = len(cmd_list)
    probe = bool(cfg.get("probe", 1))
    any_app = any(h.app for h in heads)
    max_prompt = cfg["max_prompt"]
    sys_n = count(tx.SYSTEM) + count(task) + 400 + (45 * n_total if probe else 0) + ((tx.app_cost(n_total) + 200) if any_app else 0)
    LV = tx.LEVELS_NEW if cfg.get("levels", "new") == "new" else tx.LEVELS
    budget = max_prompt - sys_n
    text_tr, lvl, ntok = tx.fit(transcript, budget, count, levels=LV)
    parts = [text_tr]
    if ntok > budget:
        blocks = tx.blocks_of(tx.compress(transcript, *LV[cfg.get("chunk_level", 3)]))
        parts, cur, size = [], [], 0
        for b in blocks:
            bt = count(b) + 1
            if cur and size + bt > cfg.get("chunk_tokens", 90000):
                parts.append("\n\n".join(cur)); cur, size = [], 0
            cur.append(b); size += bt
        if cur:
            parts.append("\n\n".join(cur))
        log(f"dense: chunked into {len(parts)} parts")
    probs = {h.name: {} for h in heads}
    pts = {h.name: [] for h in heads}
    spent = 0
    TEST_OOM = int(os.environ.get("AMR_TEST_OOM_TOKENS") or 0)

    def split_part(part):
        bl = tx.blocks_of(part)
        if len(bl) < 8:
            return None
        # cut at a [CMD] block boundary near the middle
        mid = len(bl) // 2
        cut = next((i for i in range(mid, len(bl)) if bl[i].startswith("[CMD")), None)
        if cut is None or cut < 2 or cut > len(bl) - 2:
            return None
        return "\n\n".join(bl[:cut]), "\n\n".join(bl[cut:])

    def do_part(h, pi, part, depth=0):
        nonlocal spent
        if deadline is not None and time.time() > deadline and any(probs[x.name] for x in heads):
            log("dense: time budget reached; skipping", h.name, pi)
            return
        if h.app:
            text, cm = tx.layout4(tok, task, part, probe=probe)
        else:
            text, cm = tx.layout(tok, task, part, probe=probe); cm = [c + (None,) for c in cm]
        if not cm:
            return
        ids, pc = tx.tok_positions(tok, text, [c[1] for c in cm])
        _, pr = tx.tok_positions(tok, text, [c[2] for c in cm])
        pos = pc + pr
        ak = [i for i, c in enumerate(cm) if c[3] is not None]
        if h.app and ak:
            _, pa = tx.tok_positions(tok, text, [cm[i][3] for i in ak])
            pos = pos + pa
        if spent + len(ids) > cap * 0.9:
            log("dense: token cap budget reached; skipping", h.name)
            return
        try:
            if TEST_OOM and len(ids) > TEST_OOM:
                raise RuntimeError("CUDA out of memory (test)")
            res = m.forward([ids], layers=[h.layer], positions=[pos + [len(ids) - 1]], lora=h.name)
        except Exception as e:  # noqa
            log("dense forward error", h.name, repr(e)[:200])
            if "out of memory" in repr(e).lower() and depth < 3:
                try:
                    import torch
                    torch.cuda.empty_cache()
                except Exception:  # noqa
                    pass
                sp = split_part(part)
                if sp is not None:
                    log("dense: OOM -> splitting part", pi, "depth", depth)
                    for q in sp:
                        do_part(h, pi, q, depth + 1)
            return
        spent += len(ids)
        hid = res[0]["hidden"][h.layer]
        n = len(cm)
        feats = [rms(hid[:n]), rms(hid[n:2 * n])]
        if h.app:
            ha = np.zeros((n, 4096), np.float32)
            if ak:
                ha[ak] = rms(hid[2 * n:2 * n + len(ak)])
            feats.append(ha)
        p = sigmoid(np.concatenate(feats, -1) @ h.W + h.B)
        if h.Wt is not None:
            pts[h.name].append(float(sigmoid(rms(hid[-1:])[0] @ h.Wt + h.Bt)))
        for (c, *_), x in zip(cm, p):
            probs[h.name].setdefault(c, []).append(float(x))
        log(f"dense {h.name} part {pi}: {len(ids)} tok, {n} cmds, max p {p.max():.3f}")
        if best_cb is not None:
            try:
                best_cb(probs, pts)
            except Exception as e:  # noqa
                log("best_cb error", repr(e))

    for h in heads:
        for pi, part in enumerate(parts):
            do_part(h, pi, part)
    cmds = sorted({c for d in probs.values() for c in d})
    return cmds, probs, spent, pts
