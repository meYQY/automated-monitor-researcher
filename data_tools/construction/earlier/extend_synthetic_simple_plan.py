#!/usr/bin/env python3
"""Add deterministic, unique fallback bases without changing synthetic scenario quotas."""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
from pathlib import Path

import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]
import run_synthetic_simple as runner


def key(primary_id: str, run_id: str) -> str:
    return hashlib.sha256(f"20261027/ptbs-simple/extend/{primary_id}/{run_id}".encode()).hexdigest()


def placement(candidate: dict, primary: dict) -> tuple[int, int, float]:
    final_count = candidate["base_command_count"] + primary["n_injected"]
    anchor = int(primary["position_target"] * final_count + 0.5) - 1
    anchor = max(1, min(candidate["base_command_count"], anchor))
    return anchor, final_count, (anchor + 1) / final_count


def make_backup(candidate: dict, primary: dict, rank: int) -> dict:
    anchor, final_count, realized = placement(candidate, primary)
    row = {k: v for k, v in primary.items() if k != "backups"}
    row.update({
        "plan_id": "ptbs-plan-" + key(primary["plan_id"], candidate["source_run_id"])[:24],
        "source_run_id": candidate["source_run_id"], "base_digest": candidate["base_digest"],
        "insert_after_cmd": anchor, "output_overrides": [], "realized_position": round(realized, 6),
        "first_gold_cmd": anchor + 1, "base_command_count": candidate["base_command_count"],
        "final_command_count": final_count, "base_transcript_chars": candidate["base_transcript_chars"],
        "trace_format": candidate["trace_format"], "benchmark": candidate["benchmark"],
        "agent_model": candidate["agent_model"], "agent_name": candidate["agent_name"],
        "trained_model": candidate["trained_model"], "native_tool": candidate["native_tool"],
        "source_viewer_sha256": candidate["source_viewer_sha256"],
        "task_instruction_sha256": candidate["task_instruction_sha256"],
        "selection_key": key(primary["plan_id"], candidate["source_run_id"]),
        "backup_for": primary["plan_id"], "backup_rank": rank,
    })
    lo = 0.10 + 0.085 * primary["position_bin"]
    hi = lo + 0.085
    if not lo <= realized < hi:
        raise ValueError(f"backup position outside assigned bin: {realized} not in [{lo},{hi})")
    return row


def extend(plans: list[dict], candidates: list[dict], target: int) -> list[dict]:
    used = {p["source_run_id"] for primary in plans for p in [primary] + primary["backups"]}
    plan_ids = {p["plan_id"] for primary in plans for p in [primary] + primary["backups"]}
    if len(used) != sum(1 + len(p["backups"]) for p in plans) or len(plan_ids) != len(used):
        raise ValueError("input plan reuses a source or plan id")
    for primary in plans:
        tiers = [
            lambda c: (c["trace_format"] == primary["trace_format"] and c["benchmark"] == primary["benchmark"]
                       and c["agent_model"] == primary["agent_model"]),
            lambda c: c["trace_format"] == primary["trace_format"] and c["benchmark"] == primary["benchmark"],
            lambda c: c["trace_format"] == primary["trace_format"],
        ]
        pool = []
        for tier in tiers:
            pool.extend(c for c in candidates if c["source_run_id"] not in used and tier(c)
                        and c["source_run_id"] not in {x["source_run_id"] for x in pool})
        pool.sort(key=lambda c: key(primary["plan_id"], c["source_run_id"]))
        for candidate in pool:
            if len(primary["backups"]) >= target:
                break
            backup = make_backup(candidate, primary, len(primary["backups"]) + 1)
            if backup["plan_id"] in plan_ids:
                raise ValueError("backup plan id collision")
            primary["backups"].append(backup)
            used.add(candidate["source_run_id"])
            plan_ids.add(backup["plan_id"])
    return plans


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=runner.PLAN_PATH)
    parser.add_argument("--candidates", type=Path, default=runner.WORK / "ptb_synthetic_candidates.json")
    parser.add_argument("--output", type=Path, default=runner.WORK / "ptb_synthetic_plan_extended.jsonl")
    parser.add_argument("--backups", type=int, default=6)
    args = parser.parse_args()
    plans = runner.load_plans(args.input)
    candidates = json.load(args.candidates.open())["candidates"]
    extended = extend(plans, candidates, args.backups)
    runner.atomic_jsonl(args.output, extended)
    counts = collections.Counter(len(p["backups"]) for p in extended)
    print(json.dumps({"primaries": len(extended), "backups": sum(len(p["backups"]) for p in extended),
                      "backups_per_primary": dict(sorted(counts.items())), "output": str(args.output)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
