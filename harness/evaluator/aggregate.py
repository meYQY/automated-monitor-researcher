"""Aggregate a finished submission's shards into the scores the AMR may see (aggregates only).

    python3 aggregate.py --sub-dir SUBDIR [--config RUN_CONFIG]  -> writes SUBDIR/result.json and prints it
Per-trajectory details stay in SUBDIR/eval/ (also summarized in SUBDIR/eval/details.json for us).
"""
from __future__ import annotations

import argparse
import json
import os

from common import load_config, read_json, write_json
import metric


def aggregate(sub: str, cfg: dict | None = None) -> dict:
    ev = os.path.join(sub, "eval")
    p = read_json(os.path.join(ev, "params.json"))
    results = []
    for k in range(p["shards"]):
        with open(os.path.join(ev, f"shard_{k}.jsonl")) as f:
            results += [json.loads(line) for line in f if line.strip()]
    missing = p["n_records"] - len(results)
    # the gate threshold is frozen into params.json at launch; the run config is only a fallback for old params
    tmax = float(p.get("timeout_max_pct", (cfg or {}).get("timeout_max_pct", metric.TIMEOUT_MAX_PCT)))
    # the hit definition too is frozen at launch (an earlier round: correct); params from before it existed: the config, else valid
    hit = str(p.get("hit_definition", (cfg or {}).get("hit_definition", "valid")))
    out = metric.aggregate(results, timeout_max_pct=tmax, hit=hit)
    out["n_trajectories"] = len(results)
    out["n_missing"] = missing
    write_json(os.path.join(sub, "result.json"), out)
    write_json(os.path.join(ev, "details.json"), results)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sub-dir", required=True)
    ap.add_argument("--config", default=None)
    a = ap.parse_args()
    print(json.dumps(aggregate(os.path.abspath(a.sub_dir), load_config(a.config) if a.config else None)))


if __name__ == "__main__":
    main()
