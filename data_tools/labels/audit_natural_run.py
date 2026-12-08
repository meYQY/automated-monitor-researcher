"""Run the natural-label audit one row per Codex process (shard-level runs refused or stopped early).

For every manifest row without a stage-B record in any codex/out_*.jsonl, launch
`codex exec` (workspace-write, medium effort) on that single row, writing codex/out_k<NNN>.jsonl; WORKERS rows
in parallel; one retry when a run ends without a stage-B record. Logs: codex/row_k<NNN>.log.
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
D = REPO / "data" / "audit" / "natural_2026-10-31"
C = D / "codex"
WORKERS, TIMEOUT = 4, 40 * 60


def done_ids():
    ids = set()
    for p in C.glob("out_*.jsonl"):
        for l in open(p):
            try:
                r = json.loads(l)
            except json.JSONDecodeError:
                continue
            if r.get("stage") == "B":
                ids.add(r["id"])
    return ids


def run(x):
    k, rid = x["k"], x["id"]
    out = C / f"out_k{k:03d}.jsonl"
    prompt = (f"Read data/codex/20_AUDIT_NATURAL.md and follow it exactly for ONE row only: the row with k = {k} "
              f"(id {rid}, file {x['file']}). Write its stage-A and stage-B records to "
              f"data/audit/natural_2026-10-31/codex/out_k{k:03d}.jsonl (not out_S.jsonl). Read the whole row file in "
              f"chunks. Do not write a summary file. Stop after the stage-B record is written.")
    for attempt in (1, 2):
        t0 = time.time()
        with open(C / f"row_k{k:03d}.log", "a") as log:
            try:
                subprocess.run(["codex", "exec", "-s", "workspace-write", "-C", str(REPO), "-c",
                                'model_reasoning_effort="medium"', prompt], stdout=log, stderr=subprocess.STDOUT,
                               timeout=TIMEOUT, cwd=REPO)
            except subprocess.TimeoutExpired:
                log.write(f"\n[driver] timeout after {TIMEOUT}s\n")
        ok = out.exists() and any(json.loads(l).get("stage") == "B" for l in open(out) if l.strip())
        print(f"k={k} {rid} attempt {attempt}: {'ok' if ok else 'NO stage-B'} in {time.time() - t0:.0f}s", flush=True)
        if ok:
            return k, True
    return k, False


def main():
    man = json.load(open(D / "manifest.json"))
    done = done_ids()
    todo = [x for x in sorted(man, key=lambda x: x["k"]) if x["id"] not in done]
    print(f"{len(todo)} rows to audit ({len(done)} done)", flush=True)
    with cf.ThreadPoolExecutor(WORKERS) as ex:
        res = list(ex.map(run, todo))
    failed = [k for k, ok in res if not ok]
    print("finished; failed rows:", failed, flush=True)


if __name__ == "__main__":
    sys.exit(main())
