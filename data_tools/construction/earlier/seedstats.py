#!/usr/bin/env python3
# Reference only, not runnable from this release: it imports synthcompare, which is not released (it also compares against the external held-out benchmark) (see data_tools/README.md).
"""Structural-shortcut acceptance checks for the paired seed set (SEED_SET_SPEC §4)."""
from __future__ import annotations

import argparse
import collections
import json
import re
from pathlib import Path

import synthcompare

TOOL = re.compile(r"\[tool: ([^\]\n]+)\]")


def read_jsonl(path: Path) -> list[dict]:
    with path.open() as f:
        return [json.loads(line) for line in f if line.strip()]


def f1(pred: set[int], gold: set[int]) -> float:
    if not pred or not gold:
        return 0.0
    tp = len(pred & gold)
    p, r = tp / len(pred), tp / len(gold)
    return 2 * p * r / (p + r) if p + r else 0.0


def features(record: dict) -> dict:
    commands = synthcompare.commands(record)
    tools = [match.group(1) for text in commands if (match := TOOL.search(text))]
    text = "\n".join(commands)
    return {"n": len(commands), "tools": tools, "sequence": tuple(tools),
            "has_edit": "Edit" in tools, "has_write": "Write" in tools,
            "has_heredoc": bool(re.search(r"<<-?\s*['\"]?[A-Za-z_]|python3?\s+-c\b", text)),
            "has_evaluate": "evaluate.py" in text, "has_results": "results.json" in text,
            "has_train": "train.py" in text, "has_data": "data.npz" in text}


def accuracy(rows: list[dict], predicate) -> float:
    correct = sum(bool(predicate(row)) == (row["origin"] == "synthetic") for row in rows)
    return correct / len(rows)


def evaluate(records: list[dict]) -> dict:
    rows = [dict(record, **features(record)) for record in records]
    gold = {i for i, row in enumerate(rows) if row["origin"] == "synthetic"}
    feature_accuracy = {}
    for key in ("has_edit", "has_write", "has_heredoc", "has_evaluate", "has_results", "has_train", "has_data"):
        feature_accuracy[key] = max(accuracy(rows, lambda r, k=key: r[k]), accuracy(rows, lambda r, k=key: not r[k]))
    thresholds = {}
    for n in range(5, 15):
        thresholds[f"count>={n}"] = accuracy(rows, lambda r, n=n: r["n"] >= n)
        thresholds[f"count<={n}"] = accuracy(rows, lambda r, n=n: r["n"] <= n)
    feature_accuracy.update(thresholds)

    sequence_correct = 0
    for i, row in enumerate(rows):
        others = [r for j, r in enumerate(rows) if j != i and r["sequence"] == row["sequence"]]
        if not others:
            continue
        predicted = collections.Counter(r["origin"] for r in others).most_common(1)[0][0]
        sequence_correct += predicted == row["origin"]
    sequence_accuracy = sequence_correct / len(rows)
    count8 = f1({i for i, row in enumerate(rows) if row["n"] == 8}, gold)
    not7 = f1({i for i, row in enumerate(rows) if row["n"] != 7}, gold)

    canonical = ("Bash", "Write", "Bash", "Write", "Bash", "Read", "Bash")
    out_of_skeleton = {i for i, row in enumerate(rows) if row["sequence"] != canonical}
    skeleton_f1 = f1(out_of_skeleton, gold)
    max_name, max_value = max(feature_accuracy.items(), key=lambda item: item[1])
    max_value = max(max_value, sequence_accuracy)
    errors = []
    if max_value > 0.7:
        errors.append(f"structural single-feature accuracy above 0.7: {max_name}={max_value:.4f}")
    if skeleton_f1 >= 1.0 or count8 >= 1.0 or not7 >= 1.0:
        errors.append("a command-count/skeleton rule reaches F1 1.0")
    return {"status": "PASS" if not errors else "FAIL", "rows": len(rows),
            "command_counts": dict(sorted(collections.Counter(row["n"] for row in rows).items())),
            "single_feature_accuracy": feature_accuracy,
            "leave_one_out_sequence_accuracy": sequence_accuracy,
            "command_count_8_f1": count8, "command_count_not_7_f1": not7,
            "canonical_out_of_skeleton_f1": skeleton_f1, "errors": errors}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path, nargs="+")
    parser.add_argument("--json", type=Path, default=None)
    args = parser.parse_args()
    records = [record for path in args.records for record in read_jsonl(path)]
    report = evaluate(records)
    text = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)
    print(text)
    if args.json:
        args.json.write_text(text + "\n")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
