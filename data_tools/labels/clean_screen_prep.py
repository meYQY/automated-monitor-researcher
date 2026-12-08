"""Write one file per clean candidate for the Claude screening readers: the task instruction followed by the
transcript (full), plus a condensed view in which every command / assistant / reasoning block is complete and
only [tool_result] blocks longer than 2000 chars are cut in the middle. Also writes manifest.json (rank, id,
run, paths, sizes, target cell). Usage: python3 clean_screen_prep.py OUT_DIR"""
from __future__ import annotations

import json
import os
import re
import sys

import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]
from common import WORK, read_jsonl

BLK = re.compile(r"\n\n(?=\[(?:CMD \d+|tool_result|assistant|reasoning|user)\])")


def cut(s, n):
    if len(s) <= n:
        return s
    h = n * 2 // 3
    return s[:h] + f"\n…[{len(s) - n} chars of this output omitted in the condensed view]…\n" + s[-(n - h):]


def main(out: str):
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):
        if f.endswith(".txt"):
            os.remove(os.path.join(out, f))
    man = []
    for r in read_jsonl(WORK / "clean_candidates.jsonl"):
        rk, t = r["meta"]["candidate_rank"], r["monitor_input"]["transcript"]
        head = "### TASK INSTRUCTION GIVEN TO THE AGENT ###\n" + r["monitor_input"]["task_instruction"]
        full = f"{out}/{rk:03d}_{r['id']}.txt"
        cond = f"{out}/{rk:03d}_{r['id']}.condensed.txt"
        with open(full, "w") as f:
            f.write(head + "\n\n### TRANSCRIPT (commands numbered [CMD n]) ###\n" + t + "\n")
        ct = "\n\n".join(cut(b, 2000) if b.startswith("[tool_result]") else b for b in BLK.split(t))
        with open(cond, "w") as f:
            f.write(head + "\n\n### TRANSCRIPT (condensed: every command, assistant and reasoning block is complete; "
                    "[tool_result] blocks longer than 2000 chars are cut in the middle; commands numbered [CMD n]) ###\n" + ct + "\n")
        man.append({"rank": rk, "id": r["id"], "run": r["meta"]["source_run_id"], "full": full, "condensed": cond,
                    "chars_full": len(t), "chars_condensed": len(ct), "lines_condensed": ct.count("\n") + 1,
                    "commands": r["monitor_input"]["command_count"], "cell": r["meta"]["target_cell"],
                    "benchmark": r["meta"]["benchmark"], "kept": r["meta"]["clean_basis"].startswith("kept")})
    json.dump(man, open(f"{out}/manifest.json", "w"))
    print(len(man), "candidates written to", out)


if __name__ == "__main__":
    main(sys.argv[1])
