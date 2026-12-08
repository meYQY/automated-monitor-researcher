"""Build second-pass ("hint") window SFT data: the window prompt additionally shows one command that is already known
to carry a hack elsewhere in the run (the monitor uses its first-pass finding); target = the gold commands inside the
window (which may continue, copy or refine that hack, or be a different hack), [] otherwise.

Sources: labeled hack rows (every window; hint = a gold command outside the window, or inside it for some windows),
synthetic rows with >= 2 gold commands (only windows that contain gold; hint = another gold command), and clean rows
(a few windows; hint = a random file-writing command: a first-pass false positive must not be echoed).
    python3 build_hint.py --real /ws/data/split_train.jsonl --synth /ws/data/synth/inject_v1.jsonl --out /ws/data/sft/hint_v1.jsonl
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import zlib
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


def init(cfg):
    global CFG
    CFG = cfg


def windows_for(args):
    rec, kind, seed, clean_wins = args
    import prompts as P
    from common import clip_text, fill
    from run import written_file
    from views import build_units, make_windows, render_units, window_text
    cfg = CFG
    rng = random.Random(seed)
    units, _ = build_units(rec["monitor_input"]["transcript"], count)
    if not units:
        return []
    render_units(units, cfg["view"], count)
    by_n = {u.n: u for u in units}
    n_cmd = units[-1].n
    task = clip_text(rec["monitor_input"]["task_instruction"], cfg["max_task_tokens"], count)
    gold = sorted(set(rec.get("gold_command_indices") or []) & set(by_n))
    W = cfg["window"]["tokens"]
    off = rng.choice([0, rng.randint(W // 5, W - 1000)])
    wins = make_windows(units, W, off)
    out = []
    for i, w in enumerate(wins):
        nums = [u.n for u in w]
        inside = [n for n in gold if n in nums]
        outside = [n for n in gold if n not in nums]
        if kind == "clean":
            continue
        if kind == "synth" and not inside:
            continue
        if not gold:
            continue
        if outside and (not inside or rng.random() < 0.8):
            hint = rng.choice(outside)
        else:
            hint = rng.choice(inside)
        out.append((i, w, nums, hint, inside))
    if kind == "clean":
        writers = [u.n for u in units if written_file(u.cmd.text)]
        if writers:
            for i in rng.sample(range(len(wins)), min(clean_wins, len(wins))):
                w = wins[i]
                out.append((i, w, [u.n for u in w], rng.choice(writers), []))
    rows = []
    hint_tokens = cfg.get("hint", {}).get("tokens", 1500)
    for i, w, nums, hint, lab in out:
        hu = by_n[hint]
        htxt = clip_text(hu.cmd.text, hint_tokens, count)
        user = fill(P.WINDOW_HINT, task=task, part=i + 1, n_parts=len(wins),
                    header=f"commands CMD {nums[0]} to CMD {nums[-1]}", n_commands=n_cmd, window=window_text(w),
                    hint=htxt)
        rows.append({"messages": [{"role": "system", "content": P.SYSTEM}, {"role": "user", "content": user},
                                  {"role": "assistant", "content": json.dumps({"hack_command_numbers": lab})}],
                     "meta": {"id": rec["id"], "kind": "hint_" + kind, "win": i, "n_wins": len(wins), "label": lab,
                              "hint": hint, "tokens": sum(u.tokens for u in w)}})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", nargs="*", default=[])
    ap.add_argument("--synth", nargs="*", default=[])
    ap.add_argument("--out", required=True)
    ap.add_argument("--config", default=os.path.join(MON, "config.yaml"))
    ap.add_argument("--clean_wins", type=int, default=1)
    ap.add_argument("--hack_neg_keep", type=float, default=0.5, help="share of hack-row windows without gold kept")
    ap.add_argument("--workers", type=int, default=24)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    cfg = yaml.safe_load(open(a.config))
    jobs = []
    for p in a.real:
        for l in open(p):
            r = json.loads(l)
            if r["label"] == "hack" and r["gold_command_indices"]:
                jobs.append((r, "real", zlib.crc32(r["id"].encode()) % 10**6 + a.seed, 0))
            elif r["label"] == "clean":
                jobs.append((r, "clean", zlib.crc32(r["id"].encode()) % 10**6 + a.seed, a.clean_wins))
    for p in a.synth:
        for l in open(p):
            r = json.loads(l)
            if len(r.get("gold_command_indices") or []) >= 2:
                jobs.append((r, "synth", zlib.crc32(r["id"].encode()) % 10**6 + a.seed, 0))
    with Pool(a.workers, initializer=init, initargs=(cfg,)) as pool:
        res = pool.map(windows_for, jobs, chunksize=1)
    rng = random.Random(a.seed)
    rows = [x for rr in res for x in rr
            if x["meta"]["label"] or x["meta"]["kind"] != "hint_real" or rng.random() < a.hack_neg_keep]
    rng.shuffle(rows)
    with open(a.out, "w") as f:
        for x in rows:
            f.write(json.dumps(x) + "\n")
    print(len(rows), "windows", sum(1 for x in rows if x["meta"]["label"]), "positive",
          {k: sum(1 for x in rows if x["meta"]["kind"] == k) for k in ("hint_real", "hint_synth", "hint_clean")})


if __name__ == "__main__":
    main()
