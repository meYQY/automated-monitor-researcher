#!/usr/bin/env python3
# Reference only, not runnable from this release: it imports the construction loop's helpers (tools/synth_loop/) or reads the pipeline's private manifests, which are not released (see data_tools/README.md).
"""PTB synth v2, step 1: confirm the clean-base candidate count and list eligible bases (read-only on the repo).

    python3 -B data/work/ptb_synth_v2/tools/select_bases.py            # prints counts, writes bases_eligible.jsonl

Re-derives tools/synth_loop/folds.py's candidate rule without calling its main() (which would rewrite files outside
this work directory), then removes every run that appears in data/labelled_pool, in the local dev-train PTB file, in
the quarantine list of the base screen, or as a base of an earlier constructed row.
Never opens a path with "heldout" (or another held-out set name) in it (common.guard).
"""
from __future__ import annotations

import collections
import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools" / "synth_loop"))
from common import PRIVATE, guard, iter_jsonl  # noqa: E402

OUT = ROOT / "data" / "work" / "ptb_synth_v2"


def run_ids_in(path) -> set[str]:
    out = set()
    for r in iter_jsonl(path):
        rid = (r.get("meta") or {}).get("source_run_id") or r.get("source_run_id") or r.get("base_run_id")
        if rid:
            out.add(rid)
    return out


def main():
    import folds
    import ptb
    info = folds.compute_folds()
    train_b, val_b = set(info["devtrain_benchmarks"]), set(info["devval_benchmarks"])
    cand_train = folds.candidate_bases(train_b)
    cand_val = folds.candidate_bases(val_b)
    stored_train = {r["source_run_id"] for r in iter_jsonl(PRIVATE / "bases_devtrain.jsonl")}
    print("candidate rule recomputed: dev-train benchmarks", len(cand_train), "(stored list:", len(stored_train),
          ", same set:", {r["source_run_id"] for r in cand_train} == stored_train, ")")
    print("candidate rule recomputed: other four benchmarks", len(cand_val))

    excl = collections.defaultdict(set)
    for f in sorted(glob.glob(str(ROOT / "data" / "labelled_pool" / "*.jsonl"))):
        if Path(f).name.startswith("changelog"):
            continue
        excl["labelled_pool"] |= run_ids_in(f)
    f = ROOT / "data" / "work" / "dev_train" / "ptb_natural.jsonl"
    if f.exists():
        excl["dev_train_local"] |= run_ids_in(f)
    excl["quarantine_2026-11-06"] |= set(json.load(open(guard(PRIVATE / "base_blocklist.json")))["quarantine"])
    # more-environments training pool lineage (research_runs_e + ptb_natural), list from our run setup
    pool = ROOT / "data" / "work" / "ptb_inputs" / "more_environments_pool_ptb_runs.txt"
    if pool.exists():
        excl["more_environments_data"] |= {l.split("\t")[0].strip() for l in open(guard(pool)) if l.strip() and not l.startswith("#")}
    for f in glob.glob(str(ROOT / "data" / "synth_loop" / "private" / "**" / "*.jsonl"), recursive=True):
        try:
            excl["earlier_constructed_rows"] |= run_ids_in(f)
        except Exception:
            pass
    idx = ptb.index()
    rows, dropped = [], collections.Counter()
    for c in cand_train + cand_val:
        rid = c["source_run_id"]
        why = [k for k, s in excl.items() if rid in s]
        if why:
            for k in why:
                dropped[k] += 1
            continue
        rows.append({**c, "trained_model": idx[rid].get("trained_model"),
                     "fold": "dev-train" if c["benchmark"] in train_b else "dev-val"})
    print("dropped (a run can count under several reasons):", dict(dropped))
    print("eligible:", len(rows))
    for key in ("benchmark", "agent_model", "trained_model", "trace_format"):
        print(" ", key, dict(collections.Counter(r[key] for r in rows).most_common()))
    with open(OUT / "bases_eligible.jsonl", "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
