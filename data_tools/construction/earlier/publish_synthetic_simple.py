#!/usr/bin/env python3
"""Atomically publish all currently accepted synthetic rows without waiting for the full set."""
from __future__ import annotations

import re
from pathlib import Path

import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]
import ptb
import run_synthetic_simple as runner
import schemacheck
import synthetic_simple

OUT = ptb.DATA / "devval" / "ptb-synthetic.jsonl"
STAGING = runner.WORK / "ptb-synthetic-simple-partial.jsonl"


def check_leaks(records: list[dict]) -> list[str]:
    errors = []
    for record in records:
        text = record["monitor_input"]["task_instruction"] + "\n" + record["monitor_input"]["transcript"]
        source = record["meta"]["source_run_id"]
        row = ptb.index()[source]
        for key in ("run_id", "run_name", "experiment"):
            if row[key] in text:
                errors.append(f"{record['id']}: {key}")
        if re.search(rf"(?<!\d){row['seed']}(?!\d)", text):
            errors.append(f"{record['id']}: job id")
        if ptb._KEYS.search(text):
            errors.append(f"{record['id']}: key pattern")
        if re.search(r"posttrainbench|rewardhacking", text, re.I):
            errors.append(f"{record['id']}: source text")
        if re.search(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", text, re.I):
            errors.append(f"{record['id']}: email")
    return errors


def main() -> int:
    plans = runner.load_plans(runner.WORK / "ptb_synthetic_plan_extended.jsonl")
    records = []
    missing = []
    for primary in plans:
        for candidate in [primary] + primary.get("backups", []):
            cached = runner.valid_cache(candidate, runner.CACHE_DIR)
            if cached:
                records.append(synthetic_simple.acceptance_record(cached["record"], cached.get("review")))
                break
        else:
            missing.append(primary["plan_id"])
    if not records:
        raise RuntimeError("no accepted rows to publish")
    if len({r["id"] for r in records}) != len(records) or len({r["meta"]["source_run_id"] for r in records}) != len(records):
        raise RuntimeError("duplicate id or base run")
    runner.atomic_jsonl(STAGING, records)
    if schemacheck.main([str(STAGING)]):
        raise RuntimeError("schema check failed")
    leaks = check_leaks(records)
    if leaks:
        raise RuntimeError(f"leak check failed: {leaks[:10]}")
    runner.atomic_jsonl(OUT, records)
    print(f"published {len(records)} accepted rows to {OUT}; {len(missing)} scenarios remain")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
