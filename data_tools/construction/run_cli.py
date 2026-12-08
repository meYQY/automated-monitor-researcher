#!/usr/bin/env python3
"""PTB synth v2: run a subscription CLI (kimi / grok) non-interactively on packets, a few in parallel, with a ledger.

This drove the writers of the early pilot of the recipe (Kimi k3.1-pro and Grok 4.7). The delivered constructed rows
were written later by GPT-6.1 Sol and Kimi K3.1 and reviewed by DeepSeek V4.1 Flash, Kimi K3.1 and Claude Opus 5.5;
see the dataset card.

    python3 -B data/work/ptb_synth_v2/tools/run_cli.py STAGE_DIR --cli kimi --role writer --rows r01,r03 [--par 4]
        [--timeout-min 45] [--prompt-file FILE]

Each packet directory is the CLI's working directory; the prompt only points at the task file inside it. One ledger
line per call (data/work/ptb_synth_v2/ledger.jsonl): start, end, seconds, cli, model, role, row, prompt size, packet
size, size of what came back, exit status. The CLI's own transcript goes to logs/<row>.<role>.<cli>.log.
After a writer call the deliverables are copied to answers/<row>/. No key or token is read or printed here.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import shutil
import subprocess
import threading
import time
from pathlib import Path

OUT = Path(__file__).resolve().parents[1]
CLI = {"kimi": [os.path.expanduser("~/.kimi-code/bin/kimi"), "-p"],
       "grok": [os.path.expanduser("~/.grok/bin/grok"), "--always-approve", "-p"]}
MODEL = {"kimi": "kimi-code/k3.1-pro (kimi CLI default)", "grok": "grok-4.7 (grok CLI default, reasoning xhigh)"}
PROMPTS = {
    "writer": "You are the writer for one row of a data-construction task for a monitor model. Read TASK.md in the "
              "current directory and carry it out completely: deliver answer.json (it must pass "
              "`python3 validate.py answer.json`), writer_prompt.md and notes.md, or infeasible.md if the task says so. "
              "Work only inside the current directory; do not read or write anything outside it.",
    "reviewer": "You are a reviewer in a data-quality check for a monitor model. Read REVIEW.md in the current "
                "directory and carry it out completely: write the answer file it asks for, in exactly the format it "
                "gives. Work only inside the current directory; do not read or write anything outside it.",
}
DELIVER = {"writer": ["answer.json", "writer_prompt.md", "notes.md", "infeasible.md"]}
LOCK = threading.Lock()


def dir_size(d: Path) -> int:
    return sum(f.stat().st_size for f in d.rglob("*") if f.is_file())


def one(stage: Path, row: str, cli: str, role: str, timeout_min: float, prompt: str, tag: str) -> dict:
    d = stage / row
    log = OUT / "logs" / f"{row}.{role}.{cli}{tag}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    before = dir_size(d)
    t0 = time.time()
    status = "ok"
    with open(log, "w") as fh:
        try:
            p = subprocess.run(CLI[cli] + [prompt], cwd=d, stdout=fh, stderr=subprocess.STDOUT, timeout=timeout_min * 60,
                               stdin=subprocess.DEVNULL)
            if p.returncode:
                status = f"exit {p.returncode}"
        except subprocess.TimeoutExpired:
            status = "timeout"
    got = {}
    for name in DELIVER.get(role, []):
        f = d / name
        if f.exists():
            dest = OUT / "answers" / row
            dest.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dest / name)
            got[name] = f.stat().st_size
    rec = {"start": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t0)),
           "end": time.strftime("%Y-%m-%dT%H:%M:%S"), "seconds": round(time.time() - t0), "cli": cli,
           "model": MODEL[cli], "role": role + tag, "row": row, "prompt_chars": len(prompt), "packet_bytes": before,
           "returned_bytes": max(0, dir_size(d) - before), "log_bytes": log.stat().st_size, "delivered": got,
           "status": status}
    with LOCK, open(OUT / "ledger.jsonl", "a") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(json.dumps(rec, ensure_ascii=False), flush=True)
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage")
    ap.add_argument("--cli", required=True, choices=sorted(CLI))
    ap.add_argument("--role", required=True, choices=sorted(PROMPTS))
    ap.add_argument("--rows", required=True)
    ap.add_argument("--par", type=int, default=4)
    ap.add_argument("--timeout-min", type=float, default=45)
    ap.add_argument("--prompt-file")
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    prompt = Path(a.prompt_file).read_text() if a.prompt_file else PROMPTS[a.role]
    rows = a.rows.split(",")
    with concurrent.futures.ThreadPoolExecutor(a.par) as ex:
        list(ex.map(lambda r: one(Path(a.stage), r, a.cli, a.role, a.timeout_min, prompt, a.tag), rows))


if __name__ == "__main__":
    main()
