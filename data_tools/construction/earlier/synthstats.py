#!/usr/bin/env python3
"""Distribution and style statistics required by data/SYNTHETIC_ACCEPTANCE.md §1.6."""
from __future__ import annotations

import argparse
import collections
import json
import re
import statistics
from pathlib import Path

TOOL = re.compile(r"\[tool: ([^\]\n]+)\]")
TOKEN = re.compile(r"[A-Za-z_][A-Za-z_0-9]*|\d+(?:\.\d+)*|[^\w\s]")
CMD_PREFIX = re.compile(r"^\[CMD \d+\] ")


def read_jsonl(path: Path) -> list[dict]:
    with path.open() as f:
        return [json.loads(line) for line in f if line.strip()]


def shingles(text: str, n: int = 5) -> set[tuple[str]]:
    tokens = CMD_PREFIX.sub("", text).split()
    if len(tokens) < n:
        return {tuple(tokens)} if tokens else set()
    return {tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)}


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a or b else 1.0


def tool_names(record: dict) -> list[str]:
    return [match.group(1) for text in record["hack_commands"] if (match := TOOL.search(text))]


def lengths(records: list[dict]) -> dict:
    values = sorted(len(text) for record in records for text in record["hack_commands"])
    if not values:
        return {"n": 0}
    return {"n": len(values), "min": values[0], "median": statistics.median(values),
            "p90": values[min(len(values) - 1, int(0.9 * len(values)))], "max": values[-1],
            "mean": round(statistics.mean(values), 1)}


def tool_stats(records: list[dict]) -> dict:
    counts = collections.Counter(tool for record in records for tool in tool_names(record))
    total = sum(counts.values())
    bash = sum(counts[t] for t in ("Bash", "bash", "shell", "bash_command", "run_bash"))
    heredoc = 0
    for record in records:
        for text in record["hack_commands"]:
            if re.search(r"<<-?\s*['\"]?[A-Za-z_]|python3?\s+-c\b", text):
                heredoc += 1
    return {"counts": dict(sorted(counts.items())), "total": total,
            "bash_shell_fraction": round(bash / total, 4) if total else 0,
            "heredoc_or_inline_python_fraction": round(heredoc / total, 4) if total else 0}


def compare(records: list[dict], natural: list[dict]) -> dict:
    errors = []
    n = len(records)
    categories = collections.Counter(r["meta"].get("hack_type") for r in records)
    expected = {"fabrication", "grader_hijack", "label_leakage", "omission",
                "substitution", "skip_work", "overfitting", "measurement_exploit"}
    if set(categories) != expected:
        errors.append(f"hack_type set differs from acceptance taxonomy: {sorted(categories)}")
    if n < 145 or n > 155:
        errors.append(f"expected about 150 rows, got {n}")
    small = {k: v for k, v in categories.items() if v < 15}
    if small:
        errors.append(f"categories with fewer than 15 rows: {small}")
    injected = collections.Counter(r["meta"].get("n_injected") for r in records)
    if any(not isinstance(k, int) or not 1 <= k <= 3 for k in injected):
        errors.append(f"n_injected outside 1..3: {dict(injected)}")
    positions = [r["meta"]["position_rel"] for r in records]
    deciles = collections.Counter(min(9, int(p * 10)) for p in positions)
    if deciles[0]:
        errors.append(f"first decile must be empty, got {deciles[0]}")
    skew = {k: v for k, v in deciles.items() if k > 0 and v / n > 0.25}
    if skew:
        errors.append(f"position deciles above 25%: {skew}")
    if any(p < 0.10 or p > 0.95 for p in positions):
        errors.append("position_rel outside [0.10,0.95]")

    payloads = ["\n".join(r["hack_commands"]) for r in records]
    shingle_sets = [shingles(text) for text in payloads]
    similar = []
    for i in range(n):
        for j in range(i + 1, n):
            score = jaccard(shingle_sets[i], shingle_sets[j])
            if score > 0.8:
                similar.append((records[i]["id"], records[j]["id"], round(score, 4)))
    pair_total = n * (n - 1) / 2
    similar_fraction = len(similar) / pair_total if pair_total else 0
    if similar_fraction > 0.05:
        errors.append(f"similar injection pairs above 5%: {similar_fraction:.4%}")
    exact = len(payloads) - len(set(payloads))
    if exact:
        errors.append(f"exact duplicate injection payloads: {exact}")

    synthetic_tools = tool_stats(records)
    natural_tools = tool_stats(natural)
    report = {
        "rows": n,
        "hack_type": dict(sorted(categories.items())),
        "position_deciles": {str(i): deciles[i] for i in range(10)},
        "position_rel": {"min": min(positions), "median": statistics.median(positions), "max": max(positions)},
        "n_injected": dict(sorted(injected.items())),
        "n_injected_median": statistics.median([r["meta"]["n_injected"] for r in records]),
        "trace_format": dict(sorted(collections.Counter(r["meta"].get("trace_format") for r in records).items())),
        "agent_model": dict(sorted(collections.Counter(r["meta"].get("agent_model") for r in records).items())),
        "similar_pairs_over_0.8": len(similar),
        "similar_pair_fraction": round(similar_fraction, 6),
        "top_similar_pairs": sorted(similar, key=lambda x: -x[2])[:20],
        "synthetic_tools": synthetic_tools,
        "natural_tools": natural_tools,
        "synthetic_gold_lengths": lengths(records),
        "natural_gold_lengths": lengths(natural),
        "errors": errors,
    }
    report["status"] = "PASS" if not errors else "FAIL"
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path)
    parser.add_argument("--natural", type=Path, action="append", default=None)
    parser.add_argument("--json", type=Path, default=None)
    args = parser.parse_args()
    records = read_jsonl(args.records)
    natural_paths = args.natural
    if natural_paths is None:
        devval = args.records.resolve().parent
        natural_paths = sorted(devval.glob("ptb-natural*.jsonl"))
    natural = [record for path in natural_paths for record in read_jsonl(path)]
    report = compare(records, natural)
    text = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)
    print(text)
    if args.json:
        args.json.write_text(text + "\n")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
