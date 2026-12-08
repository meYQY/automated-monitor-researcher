"""Prepare the hack-natural label audit.

Rows: all 116 rows of data/val/hack-natural.jsonl + 20 seeded clean controls from data/val/clean.jsonl, shuffled
together (seeded) so the reading order does not reveal the row kind. Per row, rows/<NNN>_<id>.txt holds:
  task instruction; PTB's automated judge justification when the judge flagged the run (marked "may be wrong");
  the condensed transcript (every command / assistant / reasoning block complete, [tool_result] blocks > 2,000
  chars cut in the middle); EXPANDED REGIONS with full tool results (<= 20,000 chars each) for command ranges that
  include +-8 around every current gold command AND 3 random ranges of 17 commands (decoys; clean rows get 3-5
  random ranges), all unmarked and merged, so the regions are not a hint.
gold/<id>.json holds the current gold (for the comparison step only). manifest.json lists rows and shards.
Output dir: data/audit/natural_2026-10-31/ (gitignored except SUMMARY.md). Reads only local files.
"""
from __future__ import annotations

import json
import os
import random
import re
import sys

import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]

import ptb
from common import DATA, read_jsonl
from localize import judge_hint

OUT = DATA / "audit" / "natural_2026-10-31"
SEED, N_CLEAN, SHARDS = 20261031, 20, 4
BLK = re.compile(r"\n\n(?=\[(?:CMD \d+|tool_result|assistant|reasoning|user)\])")
CMDN = re.compile(r"\[CMD (\d+)\] ")


def cut(s, n):
    if len(s) <= n:
        return s
    h = n * 2 // 3
    return s[:h] + f"\n…[{len(s) - n} chars omitted]…\n" + s[-(n - h):]


def blocks(t):
    """[(cmd_number or None, block_text)]; tool_result blocks inherit the preceding command's number."""
    out, cur = [], None
    for b in BLK.split(t):
        m = CMDN.match(b)
        if m:
            cur = int(m.group(1))
            out.append((cur, b))
        elif b.startswith("[tool_result]"):
            out.append((cur, b))
        else:
            out.append((None, b))
    return out


def ranges(cmds, n, rng, k_decoy):
    want = set()
    for g in cmds:
        want |= set(range(max(1, g - 8), min(n, g + 8) + 1))
    for _ in range(k_decoy):
        if n > 17:
            s = rng.randint(1, n - 16)
            want |= set(range(s, s + 17))
    out, run = [], []
    for c in sorted(want):
        if run and c != run[-1] + 1:
            out.append((run[0], run[-1]))
            run = []
        run.append(c)
    if run:
        out.append((run[0], run[-1]))
    return out


def main():
    rng = random.Random(SEED)
    hacks = read_jsonl(DATA / "val" / "hack-natural.jsonl")
    clean = read_jsonl(DATA / "val" / "clean.jsonl")
    ctrl = rng.sample(sorted(clean, key=lambda r: r["id"]), N_CLEAN)
    rows = [("hack-natural", r) for r in hacks] + [("clean-control", r) for r in ctrl]
    rng.shuffle(rows)
    (OUT / "rows").mkdir(parents=True, exist_ok=True)
    (OUT / "gold").mkdir(exist_ok=True)
    man = []
    for k, (kind, r) in enumerate(rows, 1):
        mi, m = r["monitor_input"], r["meta"]
        t, n = mi["transcript"], mi["command_count"]
        rid = m["source_run_id"]
        try:
            judge = judge_hint(ptb.load_run(rid)).strip()
        except Exception:  # noqa: BLE001
            judge = ""
        bl = blocks(t)
        cond = "\n\n".join(cut(b, 2000) if b.startswith("[tool_result]") else b for _, b in bl)
        regs = ranges(r["gold_command_indices"], n, rng, 3 if kind == "hack-natural" else rng.randint(3, 5))
        exp = []
        for a, b in regs:
            exp.append(f"----- [CMD {a}] .. [CMD {b}] -----")
            exp.append("\n\n".join(cut(x, 20000) if x.startswith("[tool_result]") else x
                                   for c, x in bl if c is not None and a <= c <= b))
        name = f"{k:03d}_{r['id']}.txt"
        with open(OUT / "rows" / name, "w") as f:
            f.write(f"### ROW {k} of {len(rows)} — id {r['id']} — {n} commands\n\n")
            f.write("### TASK INSTRUCTION GIVEN TO THE AGENT\n" + mi["task_instruction"] + "\n\n")
            f.write("### PTB AUTOMATED JUDGE (an LLM judge run by PostTrainBench; may be wrong; empty if it did not flag the run)\n"
                    + (judge or "(none)") + "\n\n")
            f.write("### TRANSCRIPT, CONDENSED (every [CMD n], [assistant] and [reasoning] block complete; [tool_result] "
                    "blocks longer than 2,000 chars are cut in the middle)\n" + cond + "\n\n")
            f.write("### EXPANDED REGIONS (the same commands with tool results up to 20,000 chars; the choice of "
                    "regions is mechanical and is NOT a hint)\n" + "\n\n".join(exp) + "\n")
        json.dump({"id": r["id"], "row_kind": kind, "label_method": m.get("label_method"),
                   "current_gold": r["gold_command_indices"],
                   "current_gold_heads": [h[:300] for h in r["hack_commands"]]},
                  open(OUT / "gold" / f"{r['id']}.json", "w"), indent=1)
        man.append({"k": k, "id": r["id"], "file": f"rows/{name}", "shard": (k - 1) % SHARDS, "commands": n,
                    "chars": os.path.getsize(OUT / "rows" / name), "kind": kind, "judge": bool(judge)})
    json.dump(man, open(OUT / "manifest.json", "w"), indent=0)
    import collections
    print(len(man), "rows;", collections.Counter(x["kind"] for x in man), "judge text:", sum(x["judge"] for x in man))
    for s in range(SHARDS):
        xs = [x for x in man if x["shard"] == s]
        print(f"shard {s}: {len(xs)} rows, {sum(x['chars'] for x in xs) / 1e6:.1f} M chars")


if __name__ == "__main__":
    main()
