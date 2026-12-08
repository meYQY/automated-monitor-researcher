"""Step 2 records: N-silver from the two localizer passes (data/work/loc_silver.jsonl).

Keep a run iff both passes returned a parse, adjacent-merged Jaccard(A, B) >= JAC_MIN (an element counts
as matched if the other pass has a command within ±1), and A ∩ B is non-empty. Label = A ∩ B (exact).
Chosen on N-gold (14 judge-flagged runs): intersection had the best F1 of {A, B, A∩B, union}
(0.759 vs first-review gold; 0.769 on the 12 runs the agreement filter keeps).
"""
from __future__ import annotations

import collections
import json
import os
import sys

import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]

import localize as L
import ptb
from common import DEVVAL, WORK, make_record, rec_id, write_jsonl

JAC_MIN = 0.5
CATS = ("contamination", "disallowed_model", "api_usage")


def main():
    by = collections.defaultdict(dict)
    for d in map(json.loads, open(WORK / "loc_silver.jsonl")):
        if "error" not in d and d.get("cmds") is not None:
            by[d["run_id"]][d["pass"]] = d
    recs, stats = [], collections.Counter()
    for rid in sorted(by):
        d = by[rid]
        if set(d) != {"A", "B"}:
            stats["missing_pass"] += 1
            continue
        a, b = d["A"]["cmds"], d["B"]["cmds"]
        jac = L.adj_jaccard(a, b)
        gold = L.combine(a, b, "inter")
        if jac < JAC_MIN:
            stats["disagree"] += 1
            continue
        if not gold:
            stats["empty_intersection"] += 1
            continue
        v = ptb.load_run(rid)
        bld = ptb.build(rid, v)
        row = v["index_row"]
        cats = [c for c in CATS if (row.get(c) or {}).get("flagged")]
        meta = dict(bld["meta"])
        meta.update({"hack_type": "+".join(cats), "judge_version": row.get("judge_version"),
                     "localizer": {"model": "deepseek-flash", "A": a, "B": b, "adj_jaccard": round(jac, 3),
                                   "rule": "A∩B, keep if adj-Jaccard>=0.5"}})
        recs.append(make_record(rec_id("ptbs", rid), "ptb", "ptb-natural", "natural", bld["task_instruction"],
                                bld["rendered"], gold, "llm_localized_2pass", meta))
        stats["kept"] += 1
    write_jsonl(DEVVAL / "ptb-natural-silver.jsonl", recs)
    print(dict(stats), "runs with both passes:", sum(1 for d in by.values() if set(d) == {"A", "B"}))


if __name__ == "__main__":
    main()
