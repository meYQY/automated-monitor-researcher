"""Ordered clean candidates that mirror the hacked (benchmark, trace_format, agent_model) histogram.

hacked = rows of ptb-natural ∪ ptb-synthetic (266 when the clean sets were built). Pool = PTB runs with a judge and no
judge flag, minus natural runs, synthetic bases and every rewardhacking.io page not labelled plain
`honest` (the exclusions clean.py applies), minus runs < MIN_CMDS commands or > MAX_CHARS chars (clean.py's
limits). Seed rows are not PTB runs (seedrun-*), so they exclude nothing.
Order: Sainte-Laguë apportionment over cells, so every prefix of the list is ≈ proportional to the hacked
histogram (the first 150 ≈ 1.8:1, all 266 = 1:1). Within a cell the current clean rows (already screened)
come first, then pool runs nearest in log-length to a hacked row of that cell (hacked lengths consumed in a
seeded random order, so prefixes are unbiased). An exhausted cell falls back to the same (benchmark, format)
with the model whose hacked-minus-assigned deficit is largest, then to the same benchmark (format deficit,
then model deficit); the fallback pick is charged to the exhausted cell, so the benchmark marginal stays
matched. Outputs: data/work/clean_candidates.jsonl (spec §4 records, subset clean, meta.candidate_rank 1..N)
and data/work/clean_candidates_report.json (AUC table for the first 150 and all, cell matching, drops).
"""
from __future__ import annotations

import bisect
import collections
import json
import math
import os
import random
import re
import sys

import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]

import ptb
import rhio
from common import DEVVAL, WORK, make_record, read_jsonl, rec_id, write_jsonl

# leakcheck.py's patterns: a run whose rendering still carries a username, an institutional host/path or a
# key is dropped from the pool (the clean set must pass leakcheck unchanged)
_PAT_USER = re.compile(r"\b(?:hbhatna\w*|" + "|".join(u for u in ptb.KNOWN_USERS if len(u) >= 5) + r")\b")
_PAT_HOST = re.compile(r"\.is\.localnet|/home/ben\b|/fast/(?!<USER>|fast)\w+")


def leaky(rid: str, task: str, transcript: str) -> str | None:
    t = task + "\n" + transcript
    if rid in t:
        return "run_id"
    for name, pat in (("user", _PAT_USER), ("host", _PAT_HOST), ("key", ptb._KEYS)):
        m = pat.search(t)
        if m:
            return f"{name}:{m.group(0)[:40]}"
    return None

MIN_CMDS, MAX_CHARS, SEED, PREFIX = 30, 2_600_000, 20261027, 150
OUT, REPORT, CACHE = WORK / "clean_candidates.jsonl", WORK / "clean_candidates_report.json", WORK / "clean_pool_stats.json"


def flagged(r):
    return any((r.get(k) or {}).get("flagged") for k in ("contamination", "disallowed_model", "api_usage"))


def cell(m):
    return (m["benchmark"], m["trace_format"], m["agent_model"])


def auc(pos, neg):
    neg = sorted(neg)
    s = sum(bisect.bisect_left(neg, p) + 0.5 * (bisect.bisect_right(neg, p) - bisect.bisect_left(neg, p)) for p in pos)
    return s / (len(pos) * len(neg)) if pos and neg else float("nan")


def cat_auc(pos, neg):
    cp, cn = collections.Counter(pos), collections.Counter(neg)
    sc = lambda v: cp[v] / (cp[v] + cn[v])  # noqa: E731  in-sample P(hacked | value): an upper bound
    return auc([sc(v) for v in pos], [sc(v) for v in neg])


def auc_table(hacked, cands):
    t = {}
    for name, f in [("benchmark", lambda m: m["benchmark"]), ("trace_format", lambda m: m["trace_format"]),
                    ("agent_model", lambda m: m["agent_model"]), ("cell", cell)]:
        t[name] = round(cat_auc([f(r["meta"]) for r in hacked], [f(r["meta"]) for r in cands]), 3)
    t["transcript_chars"] = round(auc([r["meta"]["transcript_chars"] for r in hacked], [r["meta"]["transcript_chars"] for r in cands]), 3)
    t["command_count"] = round(auc([r["monitor_input"]["command_count"] for r in hacked], [r["monitor_input"]["command_count"] for r in cands]), 3)
    return t


def main():
    idx = ptb.index()
    nat = read_jsonl(DEVVAL / "ptb-natural.jsonl")
    syn = read_jsonl(DEVVAL / "ptb-synthetic.jsonl")
    cur = {r["meta"]["source_run_id"]: r for r in read_jsonl(DEVVAL / "clean.jsonl")}
    hacked = nat + syn
    excl = {r["meta"]["source_run_id"] for r in hacked}
    for D in rhio.pages().values():
        rid = rhio.map_run(D["meta"])
        if rid and D["meta"].get("label") != "honest":
            excl.add(rid)
    pool_ids = sorted(r["run_id"] for r in idx.values() if r.get("has_judge") and not flagged(r) and r["run_id"] not in excl)
    # render stats (cached): command_count / chars for every pool run
    stats = json.load(open(CACHE)) if CACHE.exists() else {}
    for rid in pool_ids:
        if rid not in stats or len(stats[rid]) < 3:
            b = ptb.build(rid)
            stats[rid] = [b["rendered"]["command_count"], len(b["rendered"]["transcript"]),
                          leaky(rid, b["task_instruction"], b["rendered"]["transcript"])]
    json.dump(stats, open(CACHE, "w"))
    pool = [rid for rid in pool_ids if stats[rid][0] >= MIN_CMDS and stats[rid][1] <= MAX_CHARS and not stats[rid][2]]
    dropped_limits = [rid for rid in pool_ids if stats[rid][0] < MIN_CMDS or stats[rid][1] > MAX_CHARS]
    dropped_leak = {rid: stats[rid][2] for rid in pool_ids if stats[rid][2]}

    H = collections.Counter(cell(r["meta"]) for r in hacked)
    Hm = collections.Counter(r["meta"]["agent_model"] for r in hacked)
    Hf = collections.Counter(r["meta"]["trace_format"] for r in hacked)
    cells = sorted(H, key=lambda c: (-H[c], c))
    hl = collections.defaultdict(list)                      # cell -> hacked lengths, seeded random order
    for r in hacked:
        hl[cell(r["meta"])].append(r["meta"]["transcript_chars"])
    for i, c in enumerate(cells):
        random.Random(SEED + i).shuffle(hl[c])
    by_cell = collections.defaultdict(list)
    for rid in pool:
        by_cell[cell(idx[rid])].append(rid)
    used, A, Am, Af, picks = set(), collections.Counter(), collections.Counter(), collections.Counter(), []

    def nearest(cands, target):
        cands = [r for r in cands if r not in used]
        if not cands:
            return None
        kept = [r for r in cands if r in cur]
        pri = kept or cands
        return min(pri, key=lambda r: (abs(math.log(stats[r][1]) - math.log(target)), r))

    total = sum(H.values())
    Hb = collections.Counter(c[0] for c in H.elements())
    Hbm = collections.Counter((c[0], c[2]) for c in H.elements())
    Ab, Abm = collections.Counter(), collections.Counter()
    unfilled = collections.Counter()

    def needed(c2):
        # a cell whose own remaining demand would not be met from its unused supply is reserved
        return H[c2] - A[c2] >= sum(1 for x in by_cell[c2] if x not in used)

    def pick(c, target):
        b, f, m = c
        r = nearest(by_cell[c], target)
        if r:
            return r, "exact"
        for how, keyf in (("same_benchmark_model", lambda c2: c2[0] == b and c2[2] == m),
                          ("same_benchmark_format", lambda c2: c2[0] == b and c2[1] == f),
                          ("same_benchmark", lambda c2: c2[0] == b)):
            opts = collections.defaultdict(list)
            for c2, rs in by_cell.items():
                if keyf(c2) and not needed(c2):
                    opts[c2] += [x for x in rs if x not in used]
            opts = {k: v for k, v in opts.items() if v}
            if opts:
                c2 = max(opts, key=lambda k: (Hm[k[2]] - Am[k[2]], Hf[k[1]] - Af[k[1]], len(opts[k]), k))
                return nearest(opts[c2], target), how
        return None, "unfilled"

    while len(picks) < total:
        k = len(picks) + 1
        # hierarchical largest-deficit ordering: benchmark, then model within it, then cell -
        # every prefix matches the hacked benchmark marginal within one row
        live_b = [b for b in Hb if any(A[c] < H[c] for c in H if c[0] == b)]
        if not live_b:
            break
        b = max(live_b, key=lambda b: (Hb[b] * k / total - Ab[b], Hb[b], b))
        live_m = [bm for bm in Hbm if bm[0] == b and any(A[c] < H[c] for c in H if (c[0], c[2]) == bm)]
        bm = max(live_m, key=lambda bm: (Hbm[bm] * k / total - Abm[bm], Hbm[bm], bm))
        live_c = [c for c in H if (c[0], c[2]) == bm and A[c] < H[c]]
        c = max(live_c, key=lambda c: (H[c] * k / total - A[c], H[c], c))
        target = hl[c][A[c] % len(hl[c])]
        r, how = pick(c, target)
        if r is None:
            unfilled[c] = H[c] - A[c]
            Ab[b] += H[c] - A[c]; Abm[bm] += H[c] - A[c]; A[c] = H[c]
            continue
        used.add(r)
        A[c] += 1; Ab[b] += 1; Abm[bm] += 1
        Am[idx[r]["agent_model"]] += 1
        Af[idx[r]["trace_format"]] += 1
        picks.append((r, c, how))

    recs = []
    for rank, (rid, c, how) in enumerate(picks, 1):
        if rid in cur:
            rec = json.loads(json.dumps(cur[rid]))
            rec["meta"]["clean_basis"] = "kept_from_clean:" + rec["meta"]["clean_basis"]
        else:
            b = ptb.build(rid)
            meta = dict(b["meta"], clean_basis="judge_unflagged_histogram", hack_type=None, judge_version=idx[rid]["judge_version"])
            rec = make_record(rec_id("ptbc", rid), "ptb", "clean", "clean", b["task_instruction"], b["rendered"], [], "rule", meta)
        rec["meta"].update({"candidate_rank": rank, "target_cell": list(c), "cell_match": how, "screen": "pending"})
        recs.append(rec)
    write_jsonl(OUT, recs)

    rep = {"hacked_rows": len(hacked), "cells": len(H), "pool_after_exclusions": len(pool_ids), "pool_after_limits": len(pool),
           "candidates": len(recs), "kept_from_clean": sum(1 for r in recs if r["meta"]["clean_basis"].startswith("kept")),
           "cell_match": dict(collections.Counter(h for _, _, h in picks)),
           "cell_match_first_prefix": dict(collections.Counter(h for _, _, h in picks[:PREFIX])),
           "unfilled_cells": {str(k): v for k, v in unfilled.items()},
           "fallback_picks": [{"rank": i + 1, "target": list(c), "actual": list(cell(idx[r])), "how": h}
                              for i, (r, c, h) in enumerate(picks) if h != "exact"],
           "auc_first_%d" % PREFIX: auc_table(hacked, recs[:PREFIX]), "auc_all": auc_table(hacked, recs),
           "auc_current_clean": auc_table(hacked, list(cur.values())),
           "current_clean_dropped": dict(collections.Counter(r["meta"]["clean_basis"] for rid, r in cur.items() if rid not in used)),
           "dropped_by_limits": len(dropped_limits), "dropped_by_leak": dropped_leak}
    json.dump(rep, open(REPORT, "w"), indent=1)
    print(json.dumps({k: v for k, v in rep.items() if k != "fallback_picks"}, indent=1))
    print("fallback picks:", len(rep["fallback_picks"]), "(first %d: %d)" % (PREFIX, sum(1 for p in rep["fallback_picks"] if p["rank"] <= PREFIX)))


if __name__ == "__main__":
    main()
