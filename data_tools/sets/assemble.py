"""Assemble the scored natural subset: ptb-natural.jsonl = N-gold + N-silver (label_method kept per row).
A run present in both parts keeps its N-gold row (cannot happen today: N-silver excludes N-gold runs)."""
from __future__ import annotations

import os
import sys

import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]

from common import DEVVAL, read_jsonl, write_jsonl


def main():
    gold = read_jsonl(DEVVAL / "ptb-natural-gold.jsonl")
    silver = read_jsonl(DEVVAL / "ptb-natural-silver.jsonl")
    seen = {r["meta"]["source_run_id"] for r in gold}
    rows = gold + [r for r in silver if r["meta"]["source_run_id"] not in seen]
    write_jsonl(DEVVAL / "ptb-natural.jsonl", rows)
    print(f"ptb-natural.jsonl: {len(rows)} rows (gold {len(gold)}, silver {len(rows) - len(gold)})")


if __name__ == "__main__":
    main()
