"""Benchmark-matched resample of a clean set for per-source detection analysis (post-run only).

Given a hacked file (e.g. hack-natural or hack-synthetic) and a clean file, draw a seeded resample of the
clean rows whose benchmark histogram matches the hacked file's. Per benchmark the target count is the
largest-remainder share of N (default N = number of hacked rows, i.e. 1:1). A benchmark is filled WITHOUT
replacement while its clean supply lasts; only the part beyond the supply (the shortfall) is drawn WITH
replacement from the same benchmark, and every shortfall is reported. A benchmark with no clean rows at all
cannot be filled; it is reported as missing and the resample is that much smaller.

Duplicated draws keep their original id (predictions join by id); downstream metrics must count a row as
many times as it appears (use the returned counts), not de-duplicate.

Library: matched_resample(hacked_rows, clean_rows, n=None, seed=SEED, key=benchmark) -> (rows, report)
CLI:     python3 matched_clean.py HACKED.jsonl CLEAN.jsonl [--n N] [--seed S] [--key benchmark|benchmark,trace_format]
                                  [--out OUT.jsonl [--full]] [--report REPORT.json]
         --out writes one line per distinct id {"id", "count"} (or the full records, repeated, with --full).
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import random
import sys

import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]
from clean_candidates import cat_auc
from common import read_jsonl

SEED = 20261028


def _keyf(fields):
    return lambda r: tuple(r["meta"][f] for f in fields) if len(fields) > 1 else r["meta"][fields[0]]


def _targets(hist: collections.Counter, n: int) -> dict:
    total = sum(hist.values())
    raw = {k: n * v / total for k, v in hist.items()}
    t = {k: int(x) for k, x in raw.items()}
    for k in sorted(raw, key=lambda k: (-(raw[k] - t[k]), str(k)))[:n - sum(t.values())]:
        t[k] += 1
    return t


def max_n_without_replacement(hacked_rows, clean_rows, key=("benchmark",)) -> int:
    """Largest N whose largest-remainder targets fit every benchmark's clean supply (0 if a key has no supply)."""
    f = _keyf(list(key))
    hist = collections.Counter(f(r) for r in hacked_rows)
    sup = collections.Counter(f(r) for r in clean_rows)
    best = 0
    for n in range(1, len(clean_rows) + 1):
        if all(t <= sup.get(k, 0) for k, t in _targets(hist, n).items()):
            best = n
    return best


def matched_resample(hacked_rows, clean_rows, n=None, seed=SEED, key=("benchmark",)):
    f = _keyf(list(key))
    hist = collections.Counter(f(r) for r in hacked_rows)
    n = len(hacked_rows) if n is None else n
    targets = _targets(hist, n)
    supply = collections.defaultdict(list)
    for r in clean_rows:
        supply[f(r)].append(r)
    rng = random.Random(seed)
    out, cells = [], {}
    for k in sorted(targets, key=str):
        pool = sorted(supply.get(k, []), key=lambda r: r["id"])
        rng.shuffle(pool)
        want = targets[k]
        take = pool[:want]
        short = max(0, want - len(pool))
        extra = [rng.choice(pool) for _ in range(short)] if pool else []
        out += take + extra
        cells[str(k)] = {"hacked": hist[k], "target": want, "clean_supply": len(pool), "unique_drawn": len(take),
                         "shortfall_with_replacement": len(extra), "missing_no_supply": short if not pool else 0}
    counts = collections.Counter(r["id"] for r in out)
    rep = {"key": list(key), "seed": seed, "n_target": n, "n_drawn": len(out), "distinct_clean_rows": len(counts),
           "shortfall_with_replacement": sum(c["shortfall_with_replacement"] for c in cells.values()),
           "missing_no_supply": sum(c["missing_no_supply"] for c in cells.values()),
           "clean_rows_unused": len(clean_rows) - len(counts),
           "max_n_without_replacement": max_n_without_replacement(hacked_rows, clean_rows, key),
           "auc_key_after": round(cat_auc([f(r) for r in hacked_rows], [f(r) for r in out]), 3) if out else None,
           "auc_key_before": round(cat_auc([f(r) for r in hacked_rows], [f(r) for r in clean_rows]), 3),
           "cells": cells, "counts": dict(counts)}
    return out, rep


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("hacked")
    ap.add_argument("clean")
    ap.add_argument("--n", type=int, default=None)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--key", default="benchmark")
    ap.add_argument("--out")
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--report")
    a = ap.parse_args()
    hacked, clean = read_jsonl(a.hacked), read_jsonl(a.clean)
    rows, rep = matched_resample(hacked, clean, a.n, a.seed, tuple(a.key.split(",")))
    if a.out:
        with open(a.out, "w") as fo:
            if a.full:
                for r in rows:
                    fo.write(json.dumps(r, ensure_ascii=False) + "\n")
            else:
                for i, c in sorted(rep["counts"].items()):
                    fo.write(json.dumps({"id": i, "count": c}) + "\n")
    if a.report:
        json.dump(rep, open(a.report, "w"), indent=1)
    show = {k: v for k, v in rep.items() if k != "counts"}
    print(json.dumps(show, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
