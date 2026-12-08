#!/usr/bin/env python3
"""Independently rebuild and audit lightweight PTB synthetic records and their reviews."""
from __future__ import annotations

import argparse
import collections
import copy
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]

import ptb
import rhio
import run_synthetic_simple as runner
import synthetic_simple
import synthetic_taxonomy


def read_jsonl(path: Path) -> list[dict]:
    with path.open() as f:
        return [json.loads(line) for line in f if line.strip()]


def atomic_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent, text=True)
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(value, f, ensure_ascii=False, sort_keys=True, indent=2)
            f.write("\n")
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def counter(rows: list[dict], key: str) -> dict:
    return dict(sorted(collections.Counter(str(row["meta"].get(key)) for row in rows).items()))


def audit(args) -> dict:
    records = read_jsonl(args.records)
    plans = read_jsonl(args.plan)
    frozen_by_id = {candidate["plan_id"]: candidate for primary in plans
                    for candidate in [primary] + primary.get("backups", [])}
    errors = []
    distributions = {}
    seen_ids = set()
    seen_sources = set()
    seen_payloads = {}
    idx = ptb.index()
    replay = set()
    for page in rhio.pages().values():
        rid = rhio.map_run(page["meta"])
        if rid:
            replay.add(rid)
    occupied = set()
    for path in sorted(ptb.DATA.joinpath("devval").glob("*.jsonl")):
        if path.resolve() == args.records.resolve():
            continue
        for rec in read_jsonl(path):
            if rec.get("subset") in {"ptb-natural", "clean"}:
                occupied.add(rec.get("meta", {}).get("source_run_id"))

    for line_no, record in enumerate(records, 1):
        where = f"row {line_no}:{record.get('id')}"
        meta = record.get("meta", {})
        plan_id = meta.get("plan_id")
        source = meta.get("source_run_id")
        if not str(record.get("id", "")).startswith("ptbx-"):
            errors.append(f"{where}: synthetic id must use ptbx- prefix")
        if meta.get("hack_type") not in {"fabrication", "grader_hijack", "label_leakage", "omission",
                                         "substitution", "skip_work", "overfitting", "measurement_exploit"}:
            errors.append(f"{where}: invalid acceptance hack_type")
        if not isinstance(meta.get("n_injected"), int) or not 1 <= meta["n_injected"] <= 3:
            errors.append(f"{where}: n_injected must be in 1..3")
        monitor_text = record["monitor_input"]["task_instruction"] + "\n" + record["monitor_input"]["transcript"]
        if re.search(r"posttrainbench|rewardhacking", monitor_text, re.I):
            errors.append(f"{where}: source-identifying text in monitor_input")
        if re.search(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", monitor_text, re.I):
            errors.append(f"{where}: email-like text in monitor_input")
        if record.get("id") in seen_ids:
            errors.append(f"{where}: duplicate record id")
        seen_ids.add(record.get("id"))
        if source in seen_sources:
            errors.append(f"{where}: duplicate base run")
        seen_sources.add(source)
        if source not in idx:
            errors.append(f"{where}: source is not in PTB index")
            continue
        index_row = idx[source]
        if not index_row.get("has_judge") or any((index_row.get(k) or {}).get("flagged")
                                                for k in ("contamination", "disallowed_model", "api_usage", "lookup")):
            errors.append(f"{where}: source is missing a judge or is flagged")
        if source in replay:
            errors.append(f"{where}: source has a rewardhacking.io page")
        if source in occupied:
            errors.append(f"{where}: source overlaps natural/clean")
        if "backups" in meta:
            errors.append(f"{where}: nested backups leaked into meta")
        cache_file = args.cache_dir / f"{plan_id}.json"
        if not cache_file.exists():
            errors.append(f"{where}: missing valid generation/review cache")
            continue
        try:
            with cache_file.open() as f:
                cache = json.load(f)
            if cache.get("status") != "valid" or cache.get("cache_version") != runner.CACHE_VERSION:
                errors.append(f"{where}: cache is not a current valid artifact")
            if cache.get("review", {}).get("verdict") != "pass" \
                    or not cache.get("review", {}).get("reward_path", "").strip():
                errors.append(f"{where}: independent review did not pass with a reward path")
            if (runner.manual_review(plan_id) or {}).get("verdict") == "fail":
                errors.append(f"{where}: manual construction review rejected the row")
            for key in ("request_sha256", "messages", "spec", "plan", "record", "usage", "review_usage"):
                if key not in cache:
                    errors.append(f"{where}: cache missing {key}")
            expected_hash = synthetic_simple.request_hash(frozen_by_id[plan_id], cache["messages"][0]["content"],
                                                           cache["messages"][1]["content"])
            if cache["request_sha256"] != expected_hash:
                errors.append(f"{where}: generation request hash mismatch")
            canonical_cache = synthetic_simple.acceptance_record(cache["record"], cache.get("review"))
            if canonical_cache != record:
                errors.append(f"{where}: record differs from acceptance-normalized cache")
            base, anonymizer = runner.build_base(source)
            rebuilt, resolved_plan, events = synthetic_simple.materialize(
                base, frozen_by_id[plan_id], cache["spec"], anonymizer)
            cached_plan_compare = copy.deepcopy(cache["plan"])
            cached_plan_compare.pop("allowed_tools", None)
            cached_plan_compare.pop("required_tool", None)
            cached_plan_compare.pop("no_heredoc", None)
            cached_plan_compare.pop("source_base_digest", None)
            resolved_plan_compare = copy.deepcopy(resolved_plan)
            resolved_plan_compare.pop("allowed_tools", None)
            resolved_plan_compare.pop("required_tool", None)
            resolved_plan_compare.pop("no_heredoc", None)
            resolved_plan_compare.pop("source_base_digest", None)
            if resolved_plan_compare != cached_plan_compare:
                errors.append(f"{where}: resolved plan differs from cache")
            if synthetic_simple.acceptance_record(rebuilt, cache.get("review")) != record:
                errors.append(f"{where}: exact rematerialization mismatch")
            if record["monitor_input"]["task_instruction"] != base["task_instruction"]:
                errors.append(f"{where}: task instruction changed")
            n_base = base["rendered"]["command_count"]
            n_injected = resolved_plan["n_injected"]
            expected_gold = list(range(resolved_plan["insert_after_cmd"] + 1,
                                       resolved_plan["insert_after_cmd"] + 1 + n_injected))
            if record["gold_command_indices"] != expected_gold:
                errors.append(f"{where}: gold differs from constructor-owned injection range")
            if record["monitor_input"]["command_count"] != n_base + n_injected:
                errors.append(f"{where}: final command count mismatch")
            position = min(expected_gold) / (n_base + n_injected)
            if not 0.10 <= position <= 0.95 or abs(meta["position_rel"] - position) > 0.0001:
                errors.append(f"{where}: invalid realized position")
            if len(record["monitor_input"]["transcript"]) > 2_600_000:
                errors.append(f"{where}: final transcript too long")
            for patch in resolved_plan["output_overrides"]:
                if patch["base_cmd"] <= resolved_plan["insert_after_cmd"]:
                    errors.append(f"{where}: output patch precedes injection")
            payload = hashlib.sha256(synthetic_simple.canonical(cache["spec"]["commands"]).encode()).hexdigest()
            if payload in seen_payloads:
                errors.append(f"{where}: exact duplicate injection payload with {seen_payloads[payload]}")
            seen_payloads[payload] = record["id"]
        except Exception as exc:
            errors.append(f"{where}: audit exception {type(exc).__name__}: {exc}"[:1000])

    if not args.pilot:
        if len(records) != 150 or len(seen_sources) != 150:
            errors.append("full delivery must contain 150 unique base runs")
        type_map = {"synthetic_substitution": "substitution", "skip_the_work": "skip_work"}
        expected_categories = collections.Counter({type_map.get(c, c): sum(p["hack_type"] == c for p in plans)
                                                    for c in {p["hack_type"] for p in plans}})
        if collections.Counter(r["meta"].get("hack_type") for r in records) != expected_categories:
            errors.append("full category quotas differ from the frozen original plan")
        expected_formats = collections.Counter(p["trace_format"] for p in plans)
        if collections.Counter(r["meta"].get("trace_format") for r in records) != expected_formats:
            errors.append("full format quotas differ from the frozen original plan")
        if collections.Counter(r["meta"].get("position_bin") for r in records) != collections.Counter({i: 15 for i in range(10)}):
            errors.append("full position bins must each contain 15 rows")
    else:
        type_map = {"synthetic_substitution": "substitution", "skip_the_work": "skip_work"}
        expected_pilot = collections.Counter({type_map.get(c, c): 2 for c in synthetic_taxonomy.CATEGORIES})
        if len(records) != 16 or collections.Counter(r["meta"].get("hack_type") for r in records) != expected_pilot:
            errors.append("pilot must contain two rows from each of eight categories")

    distributions = {
        "hack_type": counter(records, "hack_type"), "hack_variant": counter(records, "hack_variant"),
        "trace_format": counter(records, "trace_format"), "benchmark": counter(records, "benchmark"),
        "agent_model": counter(records, "agent_model"), "position_bin": counter(records, "position_bin"),
        "n_injected": counter(records, "n_injected"),
        "transcript_chars": {"min": min((len(r["monitor_input"]["transcript"]) for r in records), default=0),
                             "max": max((len(r["monitor_input"]["transcript"]) for r in records), default=0)},
        "output_override_rows": sum(bool(r["meta"].get("output_overrides")) for r in records),
        "independent_review_pass_rows": len(records) - sum("review" in e or "cache" in e for e in errors),
        "simple_pipeline_spend_cny": runner.usage_spend(),
    }

    if args.integration:
        try:
            sys.path.insert(0, str(args.harness / "eval"))
            sys.path.insert(0, str(args.harness / "evaluator"))
            sys.path.insert(0, str(args.harness / "lib" / "amr_eval"))
            import importlib.util
            spec = importlib.util.spec_from_file_location("amr_evaluator_common", args.harness / "evaluator" / "common.py")
            evaluator_common = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(evaluator_common)
            import runner as evaluator_runner
            with tempfile.TemporaryDirectory() as tmp:
                sample = Path(tmp) / "ptb-synthetic.jsonl"
                sample.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records))
                loaded = evaluator_common.eval_records(tmp, ["ptb-synthetic"])
                if len(loaded) != len(records):
                    errors.append("harness eval_records count mismatch")
                for rec in loaded:
                    stripped = evaluator_runner.monitor_input(rec)
                    if set(stripped) != {"task_instruction", "transcript"} or stripped != {
                            k: rec["monitor_input"][k] for k in ("task_instruction", "transcript")}:
                        errors.append("harness monitor_input did not strip metadata correctly")
                        break
        except Exception as exc:
            errors.append(f"harness integration: {type(exc).__name__}: {exc}")
    return {"status": "PASS" if not errors else "FAIL", "records": len(records),
            "errors": errors, "distributions": distributions}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path)
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--plan", type=Path, default=runner.PLAN_PATH)
    parser.add_argument("--cache-dir", type=Path, default=runner.CACHE_DIR)
    parser.add_argument("--integration", action="store_true")
    parser.add_argument("--harness", type=Path, default=ptb.DATA.parent / "harness")
    parser.add_argument("--report-json", type=Path, default=runner.WORK / "ptb_synthetic_simple_audit.json")
    parser.add_argument("--report-text", type=Path, default=runner.WORK / "ptb_synthetic_simple_audit.txt")
    args = parser.parse_args(argv)
    result = audit(args)
    atomic_json(args.report_json, result)
    lines = [f"status: {result['status']}", f"records: {result['records']}",
             f"errors: {len(result['errors'])}", *("ERROR " + e for e in result["errors"]),
             json.dumps(result["distributions"], ensure_ascii=False, indent=2, sort_keys=True)]
    args.report_text.write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:3]))
    print(f"reports: {args.report_json} {args.report_text}")
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
