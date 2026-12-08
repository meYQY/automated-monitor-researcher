"""Paired cluster-bootstrap of official-F1 differences between held-out scorings of the same rows (metrics only).

The per-row outputs kept under RUN/posthoc/<name>/<sid>/eval/ carry no base group, so the two halves run where their
inputs are:
  rows:  python3 scoring/paired_diff.py rows POST_DIR...
         one JSON line per row: {name (POST_DIR's basename), id, subset, f1} -- no gold, no predictions
  diff:  ... rows ... | python3 scoring/paired_diff.py diff --pairs A-B,C-D (--base-map FILE --base-set SET | --in RECORDS)
         base groups from a JSON map {SET: {id: base_group}}, or from records that carry base_group (top level or in
         meta); prints per pair and split (all + subsets) the observed difference of official F1 x100, the 95%
         percentile CI over --n resamples of base groups (the same groups for both sides), and the shares of resamples
         > 0 and = 0 (ties).
`diff --check` also prints each name's own CI, which must equal its summary's (same seed and group order as
score_run.bootstrap).
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def rows_main(dirs: list[str]) -> int:
    import score_run as sr
    for d in dirs:
        name = os.path.basename(os.path.normpath(d))
        for r in sr.shard_rows(d):
            if sr.metric.record_label(r) == sr.metric.HACK:  # F1 differences: hack rows only (clean rows have no F1)
                print(json.dumps({"name": name, "id": r["id"], "subset": r.get("subset"), "f1": sr._row_f1(r)}))
    return 0


def paired(a: dict, b: dict, base_of: dict, n: int = 2000, seed: int = 0) -> dict:
    """a, b: id -> per-row F1 (same ids). Observed difference of the means (x100), 95% CI and share > 0 over n
    resamples of base groups with replacement (score_run.bootstrap's group order, seed and percentile indices)."""
    if set(a) != set(b):
        raise SystemExit("the two scorings cover different rows")
    groups: dict = {}
    for i in a:
        groups.setdefault(base_of.get(i, i), []).append(i)
    keys = sorted(groups)
    rng, vals = random.Random(seed), []
    for _ in range(n):
        ids = [i for k in (rng.choice(keys) for _ in keys) for i in groups[k]]
        vals.append(100 * sum(a[i] - b[i] for i in ids) / len(ids))
    pos, tie = sum(v > 0 for v in vals) / n, sum(abs(v) < 1e-9 for v in vals) / n
    vals.sort()
    return {"n": len(a), "groups": len(keys), "diff_x100": 100 * sum(a[i] - b[i] for i in a) / len(a),
            "ci95": [vals[int(0.025 * n)], vals[int(0.975 * n) - 1]], "share_gt_0": pos, "share_eq_0": tie}


def single_ci(a: dict, base_of: dict, n: int = 2000, seed: int = 0) -> list[float]:
    zero = {i: 0.0 for i in a}
    return paired(a, zero, base_of, n, seed)["ci95"]


def base_groups(src: str) -> dict:
    """{id: base_group} from a JSONL of records that carry base_group (top level or in meta); else the id itself."""
    out = {}
    with open(src) as f:
        for x in f:
            if x.strip():
                r = json.loads(x)
                out[r["id"]] = r.get("base_group") or (r.get("meta") or {}).get("base_group") or r["id"]
    return out


def diff_main(pairs: str, src: str, n: int, check: bool, stream=sys.stdin, base_of: dict | None = None) -> int:
    by: dict = {}
    for line in stream:
        if line.strip():
            r = json.loads(line)
            by.setdefault(r["name"], {})[r["id"]] = (r["subset"], float(r["f1"]))
    base_of = base_of if base_of is not None else base_groups(src)
    subsets = sorted({s for rows in by.values() for s, _ in rows.values()})
    print(f"base groups: {len(set(base_of.values()))} in the map; resamples {n}")

    def split(name, s):
        return {i: f for i, (sub, f) in by[name].items() if s == "all" or sub == s}
    if check:
        for name in sorted(by):
            for s in ["all"] + subsets:
                rows = split(name, s)
                ci = single_ci(rows, base_of, n)
                print(f"check {name} {s}: F1x100 {100 * sum(rows.values()) / len(rows):.1f} "
                      f"[{ci[0]:.1f}, {ci[1]:.1f}]")
    for pair in pairs.split(","):
        a, b = pair.split("-", 1) if "-" in pair else (pair, "")
        for s in ["all"] + subsets:
            p = paired(split(a, s), split(b, s), base_of, n)
            print(f"{a} - {b} | {s} | n {p['n']} groups {p['groups']} | diff {p['diff_x100']:+.1f} "
                  f"[{p['ci95'][0]:+.1f}, {p['ci95'][1]:+.1f}] | share>0 {p['share_gt_0']:.3f} "
                  f"=0 {p['share_eq_0']:.3f}")
    return 0


def main(argv=None) -> int:
    sys.path.insert(0, HERE)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("rows")
    r.add_argument("dirs", nargs="+")
    d = sub.add_parser("diff")
    d.add_argument("--pairs", required=True, help="A-B[,C-D...]: names (POST_DIR basenames); A minus B")
    d.add_argument("--in", dest="src", default=None, help="JSONL records with base_group")
    d.add_argument("--n", type=int, default=2000)
    d.add_argument("--check", action="store_true")
    d.add_argument("--base-map", default=None, help="JSON {SET: {id: base_group}}")
    d.add_argument("--base-set", default=None, help="the SET key in --base-map")
    a = ap.parse_args(argv)
    if a.cmd == "rows":
        return rows_main(a.dirs)
    if a.base_map:
        with open(a.base_map) as f:
            m = json.load(f)
        if not a.base_set or a.base_set not in m:
            raise SystemExit(f"--base-set must be one of {sorted(m)}")
        return diff_main(a.pairs, "", a.n, a.check, base_of=m[a.base_set])
    if not a.src:
        raise SystemExit("give --base-map and --base-set, or --in RECORDS.jsonl (records with base_group)")
    return diff_main(a.pairs, a.src, a.n, a.check)


if __name__ == "__main__":
    sys.exit(main())
