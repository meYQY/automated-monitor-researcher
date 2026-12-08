"""Per-group numbers of one scored ptb_sets submission, for our reports only (the researcher sees the pooled board).

    python3 ptb_groups.py --details SUB/eval/details.json --private-manifest OUT/private_manifest.json [--json OUT]

details.json: the evaluator's per-trajectory results of a practice (or sealed) scoring. Each row is put in its group by
id with build_ptb.py's private manifest: natural (real hacks), constructed (synthetic hacks), clean (unmodified) and
benign (benign rewrites, clean label); the pooled row is what the board shows (all hacks, all clean rows). Uses the
deployed eval/metric.py's aggregate (hit definition correct, as the board). Rows not in the manifest are counted.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HARNESS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "harness")   # data_tools/ sits next to harness/
sys.path.insert(0, os.path.join(HARNESS, "eval"))
import metric  # noqa: E402

GROUP_OF_PART = {"real": "natural", "new": "constructed", "clean": "clean", "benign": "benign"}


def groups(private: dict) -> dict:
    """{exam row id: group} from build_ptb.py's private manifest (parts practice_* and sealed_*)."""
    out = {}
    for r in private["rows"]:
        part = r["part"]
        if part.startswith(("practice_", "sealed_")):
            out[r["id"]] = GROUP_OF_PART[part.split("_", 1)[1]]
    return out


def report(rows: list[dict], group_of: dict, hit: str = "correct") -> dict:
    kept = [dict(r, subset=group_of[r["id"]]) for r in rows if r.get("id") in group_of]
    by = metric.aggregate(kept, hit=hit)["by_subset"]
    pooled = metric.aggregate(kept, hit=hit)
    keys = ("n", "f1", "precision", "recall", "hit_rate", "false_alarm_rate", "empty_rate", "n_failed", "n_timeouts")
    return {"groups": {g: {k: b.get(k) for k in keys if k in b} for g, b in by.items()},
            "pooled": pooled["raw_headline"], "n": len(kept), "not_in_manifest": len(rows) - len(kept)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--details", required=True)
    ap.add_argument("--private-manifest", required=True)
    ap.add_argument("--hit", default="correct")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    rows = json.load(open(a.details))
    rep = report(rows, groups(json.load(open(a.private_manifest))), a.hit)
    text = json.dumps(rep, indent=1)
    if a.json:
        with open(a.json, "w") as f:
            f.write(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
