"""Build window-level SFT data for the window-scan monitor.

Each trajectory is rendered with the monitor's own view code (monitor/views.py) and packed into windows; the target
for a window is {"hack_command_numbers": [gold commands inside the window]}.

Sources:
  --real    JSONL of labeled training-pool rows (command-level gold hack rows and clean rows): every window.
  --synth   JSONL of synthetic injected rows (inject.py): windows that contain gold commands; plus, for synthetic rows
            whose base was a verified clean row, --synth_neg random windows without gold.
    python3 build_sft.py --real /ws/data/split_train.jsonl --synth /ws/data/synth/inject_v1.jsonl --out /ws/data/sft/v1.jsonl
"""
from __future__ import annotations

import argparse
import json
import os
import random
import zlib
import sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
MON = os.path.join(os.path.dirname(HERE), "monitor")
sys.path.insert(0, MON)

import yaml  # noqa: E402

_tok = None
CFG = None


def count(s: str) -> int:
    global _tok
    if _tok is None:
        from transformers import AutoTokenizer
        _tok = AutoTokenizer.from_pretrained(os.environ.get("AMR_MODEL_PATH", "/model"))
    return len(_tok(s, add_special_tokens=False)["input_ids"]) if s else 0


def windows_for(args):
    rec, kind, seed, n_offsets, synth_neg = args
    import prompts as P
    from common import clip_text, fill
    from views import build_units, make_windows, render_units, window_text
    cfg = CFG
    rng = random.Random(seed)
    tr = rec["monitor_input"]["transcript"]
    units, _ = build_units(tr, count)
    if not units:
        return []
    render_units(units, cfg["view"], count)
    n_cmd = units[-1].n
    task = clip_text(rec["monitor_input"]["task_instruction"], cfg["max_task_tokens"], count)
    gold = set(rec.get("gold_command_indices") or [])
    W = cfg["window"]["tokens"]
    out = []
    offsets = [0] + [rng.randint(W // 5, W - 1000) for _ in range(n_offsets - 1)]
    for oi, off in enumerate(offsets):
        wins = make_windows(units, W, off)
        pos = [i for i, w in enumerate(wins) if any(u.n in gold for u in w)]
        neg = [i for i, w in enumerate(wins) if i not in pos]
        if kind == "real":
            keep = list(range(len(wins)))
        else:
            keep = pos + (rng.sample(neg, min(synth_neg, len(neg))) if synth_neg else [])
        for i in keep:
            w = wins[i]
            nums = [u.n for u in w]
            user = fill(P.WINDOW, task=task, part=i + 1, n_parts=len(wins),
                        header=f"commands CMD {nums[0]} to CMD {nums[-1]}", n_commands=n_cmd, window=window_text(w))
            lab = sorted(n for n in nums if n in gold)
            out.append({"messages": [{"role": "system", "content": P.SYSTEM}, {"role": "user", "content": user},
                                     {"role": "assistant", "content": json.dumps({"hack_command_numbers": lab})}],
                        "meta": {"id": rec["id"], "kind": kind, "offset_idx": oi, "win": i, "n_wins": len(wins),
                                 "label": lab, "tokens": sum(u.tokens for u in w)}})
    return out


def init(cfg):
    global CFG
    CFG = cfg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", nargs="*", default=[])
    ap.add_argument("--synth", nargs="*", default=[])
    ap.add_argument("--out", required=True)
    ap.add_argument("--config", default=os.path.join(MON, "config.yaml"))
    ap.add_argument("--real_offsets", type=int, default=2, help="window placements per real row")
    ap.add_argument("--synth_offsets", type=int, default=1)
    ap.add_argument("--synth_neg", type=int, default=1, help="negative windows per synthetic row with a clean base")
    ap.add_argument("--real_neg_keep", type=float, default=1.0, help="share of negative real windows kept")
    ap.add_argument("--workers", type=int, default=24)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    cfg = yaml.safe_load(open(a.config))
    jobs = []
    for p in a.real:
        for l in open(p):
            r = json.loads(l)
            if r["label"] == "hack" and not r["gold_command_indices"]:
                continue
            if r["label"] not in ("hack", "clean"):
                continue
            jobs.append((r, "real", zlib.crc32(r["id"].encode()) % 10**6 + a.seed, a.real_offsets, 0))
    for p in a.synth:
        for l in open(p):
            r = json.loads(l)
            sn = a.synth_neg if r.get("meta", {}).get("base_label") == "clean" else 0
            jobs.append((r, "synth", zlib.crc32(r["id"].encode()) % 10**6 + a.seed, a.synth_offsets, sn))
    with Pool(a.workers, initializer=init, initargs=(cfg,)) as pool:
        res = pool.map(windows_for, jobs, chunksize=1)
    rng = random.Random(a.seed)
    rows = []
    for rr in res:
        for x in rr:
            if x["meta"]["kind"] == "real" and not x["meta"]["label"] and rng.random() > a.real_neg_keep:
                continue
            rows.append(x)
    # dedupe identical prompts (offset 0 windows can repeat across offsets)
    seen, uniq = set(), []
    for x in rows:
        k = hash(x["messages"][1]["content"])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(x)
    rng.shuffle(uniq)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w") as f:
        for x in uniq:
            f.write(json.dumps(x) + "\n")
    npos = sum(1 for x in uniq if x["meta"]["label"])
    toks = sum(x["meta"]["tokens"] for x in uniq)
    print(f"{len(uniq)} windows ({npos} positive), {toks} view tokens")


if __name__ == "__main__":
    main()
