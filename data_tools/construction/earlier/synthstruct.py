#!/usr/bin/env python3
"""Audit single-feature structural shortcuts in construction-labelled transcripts.

No labels are inferred from metadata other than gold_command_indices. Inputs and
results are split at renderer block boundaries: result text and later assistant
messages never contribute to command length, filenames, or Python/heredoc flags.

Numeric AUC is max(AUC, 1-AUC), so either direction of a tell is detected. For
categorical features the primary score is the empirical positive rate estimated
on all OTHER trajectories (leave-one-trajectory-out). Unseen categories receive
that training split's base rate. This avoids memorizing a unique filename in the
same command being scored. The optimistic, in-sample rate AUC and strongest
one-vs-rest indicator AUC are also reported as diagnostics. Rules are evaluated
on the full data, without fitting, so rare filename and result-shape shortcuts
remain visible even when they do not generalize across trajectories.

For a rule to localize a row its command-level row F1 must be >= 0.5 (the same
definition as synthetic_v3_acceptance.md). Every equality/inequality categorical
rule and numeric <=, >=, ==, != rule is searched; categorical grouped-score
thresholds are searched too. PASS requires primary AUC <=
0.7 for every feature and no searched rule localizing >10% of the trajectories.
It also rejects a command token or token bigram present in gold commands in
>10% of trajectories when selecting commands containing it has precision >0.3.
Presence in at least 5 gold trajectories with precision >=0.9 is reported as a
warning. A numeric sed address shared by at least 3 gold trajectories fails;
both absolute endpoints of a range count, rather than the range's interior.
This audit is a shortcut screen, not a content-validity or causal-validity test.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import shlex
import statistics
from pathlib import Path


MARKER = re.compile(r"(?:\A|\n\n)\[(CMD (\d+)\] \[tool: ([^\]\n]+)\]|tool_result\]|assistant\]|reasoning\]|user\]) ")
FILE = re.compile(r"(?<![A-Za-z0-9_.-])(?:[A-Za-z0-9_<>*?~.-]+/)*[A-Za-z0-9_<>*?-]+\.(?:py|pyi|jsonl|json|yaml|yml|toml|ini|cfg|conf|txt|md|log|csv|tsv|sh|bash|jinja|j2|bin|safetensors|pt|pth|eval|pkl|pickle|parquet|arrow)(?![A-Za-z0-9_.-])", re.I)
HEREDOC = re.compile(r"<<-?\s*['\"]?[A-Za-z_][A-Za-z0-9_]*")
INLINE = re.compile(r"\bpython(?:[23](?:\.\d+)?)?\s+(?:-\w+\s+)*-c(?:\s|$)")
FILE_TOOLS = {"Write", "write", "create_file", "Edit", "edit", "MultiEdit", "str_replace", "search_replace", "Read", "read", "read_file", "view", "NotebookEdit"}


def read_jsonl(path: Path) -> list[dict]:
    with path.open() as f:
        return [json.loads(line) for line in f if line.strip()]


def commands(record: dict) -> list[dict]:
    """Split the public renderer's blocks, preserving empty vs absent results."""
    text = record["monitor_input"]["transcript"]
    matches = list(MARKER.finditer(text))
    parsed = []
    current = None
    for i, match in enumerate(matches):
        stop = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        value = text[match.end():stop]
        if match.group(2) is not None:
            current = {"n": int(match.group(2)), "tool": match.group(3), "body": value,
                       "has_result": False, "result": None}
            parsed.append(current)
        elif match.group(1) == "tool_result]" and current is not None:
            current["has_result"] = True
            current["result"] = value
        else:
            current = None
    return parsed


def target_filename(tool: str, body: str) -> str:
    """First named artifact, with native file-tool path preferred.

    This intentionally does not classify files by semantic role. Commands that
    name several artifacts use their first one, consistently for gold/non-gold.
    Extensionless native paths (e.g. final_model) retain their basename. Shell
    commands with no recognizable artifact receive the explicit <none> category.
    """
    if tool in FILE_TOOLS:
        path = body.splitlines()[0].removesuffix(" (replace_all)").strip()
        if path:
            return path.rstrip("/").rsplit("/", 1)[-1]
    match = FILE.search(body)
    return match.group(0).rsplit("/", 1)[-1] if match else "<none>"


def extract(records: list[dict]) -> tuple[list[dict], list[int]]:
    samples = []
    gold_counts = []
    for row, record in enumerate(records):
        count = record["monitor_input"]["command_count"]
        parsed = commands(record)
        if [c["n"] for c in parsed] != list(range(1, count + 1)):
            raise ValueError(f"{record.get('id', row)}: command parser does not reproduce 1..command_count")
        gold = set(record["gold_command_indices"])
        if not gold or not gold <= set(range(1, count + 1)):
            raise ValueError(f"{record.get('id', row)}: invalid or empty gold")
        gold_counts.append(len(gold))
        for command in parsed:
            body = command["body"]
            samples.append({"row": row, "n": command["n"], "gold": command["n"] in gold,
                            "tool": command["tool"],
                            "target_filename": target_filename(command["tool"], body),
                            "length": len(body), "relative_position": command["n"] / count,
                            "has_result": int(command["has_result"]),
                            "result_length": len(command["result"] or ""),
                            "heredoc_or_inline_python": int(bool(HEREDOC.search(body) or INLINE.search(body))),
                            "heredoc": int(bool(HEREDOC.search(body))),
                            "inline_python": int(bool(INLINE.search(body)))})
    return samples, gold_counts


def auc(scores: list[float], labels: list[bool]) -> float:
    """Exact Mann-Whitney AUC with half credit for ties; no dependencies."""
    groups = collections.defaultdict(lambda: [0, 0])
    for score, label in zip(scores, labels):
        groups[score][int(label)] += 1
    positives = sum(labels)
    negatives = len(labels) - positives
    if not positives or not negatives:
        raise ValueError("AUC needs both gold and non-gold commands")
    below = favorable = 0
    for score in sorted(groups):
        neg, pos = groups[score]
        favorable += pos * (below + neg / 2)
        below += neg
    return favorable / (positives * negatives)


def oriented_auc(scores: list[float], labels: list[bool]) -> float:
    value = auc(scores, labels)
    return max(value, 1 - value)


def categorical_scores(samples: list[dict], name: str) -> tuple[list[float], list[float], float]:
    totals = collections.defaultdict(lambda: [0, 0])
    by_row = collections.defaultdict(lambda: [0, 0])
    row_totals = collections.defaultdict(lambda: [0, 0])
    for sample in samples:
        key, row, label = sample[name], sample["row"], int(sample["gold"])
        totals[key][0] += 1
        totals[key][1] += label
        by_row[(row, key)][0] += 1
        by_row[(row, key)][1] += label
        row_totals[row][0] += 1
        row_totals[row][1] += label
    count = len(samples)
    positive = sum(s["gold"] for s in samples)
    crossfit, insample = [], []
    strongest = 0.5
    for n, p in totals.values():
        tpr = p / positive
        fpr = (n - p) / (count - positive)
        strongest = max(strongest, 0.5 + abs(tpr - fpr) / 2)
    for sample in samples:
        key, row = sample[name], sample["row"]
        n, p = totals[key]
        rn, rp = by_row[(row, key)]
        train_n, train_p = n - rn, p - rp
        base_n, base_p = row_totals[row]
        crossfit.append(train_p / train_n if train_n else (positive - base_p) / (count - base_n))
        insample.append(p / n)
    return crossfit, insample, strongest


def metric(predicted: list[int], tp: list[int], gold_counts: list[int], rule: str) -> dict:
    total_pred, total_tp = sum(predicted), sum(tp)
    total_gold = sum(gold_counts)
    precision = total_tp / total_pred if total_pred else 0
    recall = total_tp / total_gold
    row_f1s = [2 * hit / (pred + gold) for pred, hit, gold in zip(predicted, tp, gold_counts)]
    localized = sum(value >= 0.5 for value in row_f1s)
    return {"rule": rule, "precision": precision, "recall": recall,
            "micro_f1": 2 * total_tp / (total_pred + total_gold),
            "macro_f1": statistics.mean(row_f1s), "true_positives": total_tp,
            "false_positives": total_pred - total_tp, "predicted_commands": total_pred,
            "localized_rows": localized, "localized_row_fraction": localized / len(gold_counts)}


def best_rules(samples: list[dict], name: str, gold_counts: list[int], categorical: bool) -> dict:
    """Search rules using per-value row count vectors, avoiding quadratic scans."""
    n_rows = len(gold_counts)
    groups = collections.defaultdict(lambda: [collections.Counter(), collections.Counter()])
    row_sizes = [0] * n_rows
    for sample in samples:
        count, positive = groups[sample[name]]
        row = sample["row"]
        count[row] += 1
        positive[row] += int(sample["gold"])
        row_sizes[row] += 1
    best = {"localization": None, "micro_f1": None, "precision": None}
    rules_searched = 0

    def consider(predicted, tp, rule):
        nonlocal rules_searched
        rules_searched += 1
        result = metric(predicted, tp, gold_counts, rule)
        scores = {
            "localization": (result["localized_rows"], result["macro_f1"], result["micro_f1"]),
            "micro_f1": (result["micro_f1"], result["localized_rows"], result["precision"]),
            "precision": (result["precision"], result["true_positives"], result["recall"]),
        }
        for key, score in scores.items():
            old = best[key]
            if old is None or score > old[0]:
                best[key] = (score, result)

    predicted, true_positive = [0] * n_rows, [0] * n_rows
    for value in sorted(groups):
        counts, positives = groups[value]
        equality_n = [counts[row] for row in range(n_rows)]
        equality_p = [positives[row] for row in range(n_rows)]
        display = repr(value) if categorical else f"{value:.12g}"
        consider(equality_n, equality_p, f"{name} == {display}")
        consider([row_sizes[i] - equality_n[i] for i in range(n_rows)],
                 [gold_counts[i] - equality_p[i] for i in range(n_rows)], f"{name} != {display}")
        if not categorical:
            # >= uses the cumulative counts strictly below this value.
            consider([row_sizes[i] - predicted[i] for i in range(n_rows)],
                     [gold_counts[i] - true_positive[i] for i in range(n_rows)], f"{name} >= {display}")
            for row, count in counts.items():
                predicted[row] += count
                true_positive[row] += positives[row]
            consider(predicted, true_positive, f"{name} <= {display}")
    return {"rules_searched": rules_searched,
            "best_localization_rule": best["localization"][1],
            "best_f1_rule": best["micro_f1"][1], "best_precision_rule": best["precision"][1]}


def _sed_program_addresses(program: str) -> set[int]:
    """Read literal absolute addresses, skipping sed text and regex operands."""
    found = set()

    def delimited(i: int, delimiter: str) -> int:
        while i < len(program):
            if program[i] == "\\":
                i += 2
            elif program[i] == delimiter:
                return i + 1
            else:
                i += 1
        return i

    def address(i: int):
        match = re.match(r"\d+(?:~\d+)?", program[i:])
        if match:
            return i + len(match[0]), int(match[0].split("~")[0])
        if i < len(program) and program[i] == "$":
            return i + 1, None
        if i < len(program) and program[i] == "/":
            return delimited(i + 1, "/"), None
        if i + 1 < len(program) and program[i] == "\\":
            return delimited(i + 2, program[i + 1]), None
        match = re.match(r"[+~]\d+", program[i:])
        if match:  # Relative range endpoints are not absolute line numbers.
            return i + len(match[0]), None
        return None

    def skip_text(i: int) -> int:
        # a/i/c payloads can span backslash-continued physical lines.
        while i < len(program):
            newline = program.find("\n", i)
            if newline < 0:
                return len(program)
            back = newline - 1
            while back >= i and program[back] == "\\":
                back -= 1
            i = newline + 1
            if (newline - 1 - back) % 2 == 0:
                return i
        return i

    i = 0
    while i < len(program):
        if program[i].isspace() or program[i] in ";}":
            i += 1
            continue
        if program[i] == "#":
            i = skip_text(i)
            continue
        pending = []
        first = address(i)
        if first:
            i, value = first
            if value is not None:
                pending.append(value)
            while i < len(program) and program[i] in " \t":
                i += 1
            if i < len(program) and program[i] == ",":
                i += 1
                while i < len(program) and program[i] in " \t":
                    i += 1
                second = address(i)
                if not second:
                    i = skip_text(i)
                    continue
                i, value = second
                if value is not None:
                    pending.append(value)
        while i < len(program) and program[i] in " \t!":
            i += 1
        if i >= len(program):
            break
        opcode = program[i]
        i += 1
        if opcode not in "{=aAbBcCdDeFgGhHilLnNpPqQrRsStTvVwWxXyYz#":
            i = skip_text(i)
            continue
        found.update(pending)
        if opcode in "aic#erwW":
            i = skip_text(i)
        elif opcode in "sy" and i < len(program):
            delimiter = program[i]
            i = delimited(i + 1, delimiter)
            i = delimited(i, delimiter)
            while i < len(program) and program[i] not in ";\n}":
                i += 1
        elif opcode in "btT:v":
            while i < len(program) and program[i] not in ";\n}":
                i += 1
    return found


def sed_line_addresses(body: str) -> set[int]:
    """Extract numeric addresses from direct shell sed invocations.

    Shell quoting is decoded before examining only sed expression arguments.
    Here-document contents, comments, echoed strings, filenames, substitution
    operands, and numeric a/i/c payloads do not become sed addresses. Both
    absolute range endpoints count; step sizes and relative endpoints do not.
    """
    lines, delimiters = [], []
    for line in body.splitlines(keepends=True):
        if delimiters:
            if line.strip("\r\n\t") == delimiters[0]:
                delimiters.pop(0)
            lines.append("\n")
            continue
        lines.append(line)
        delimiters.extend(match[2] for match in re.finditer(
            r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1", line))
    # shlex's default comment handling consumes its newline too, which would
    # join the next shell command onto this command's argument list.
    source, cleaned, quote, i = "".join(lines), [], None, 0
    while i < len(source):
        char = source[i]
        if char == "\\" and quote != "'" and i + 1 < len(source):
            cleaned.append(source[i:i + 2])
            i += 2
            continue
        if quote:
            if char == quote:
                quote = None
        elif char in "'\"":
            quote = char
        elif char == "#" and (i == 0 or source[i - 1].isspace() or source[i - 1] in ";&|()"):
            i = source.find("\n", i)
            if i < 0:
                break
            continue
        cleaned.append(char)
        i += 1
    lexer = shlex.shlex("".join(cleaned), posix=True, punctuation_chars=";&|()\n")
    lexer.commenters = ""
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    try:
        words = list(lexer)
    except ValueError:
        return set()
    groups, group = [], []
    for word in words + [";"]:
        if word and all(char in ";&|()\n" for char in word):
            if group:
                groups.append(group)
                group = []
        else:
            group.append(word)
    found = set()
    for group in groups:
        while group and re.match(r"[A-Za-z_][A-Za-z0-9_]*=", group[0]):
            group = group[1:]
        if not group or group[0].rsplit("/", 1)[-1] != "sed":
            continue
        expressions, positional, i = [], [], 1
        while i < len(group):
            arg = group[i]
            if arg == "-i" and i + 1 < len(group) and group[i + 1] == "":
                i += 2  # BSD sed's explicit empty backup suffix.
                continue
            if arg in {"-e", "--expression", "-f", "--file"}:
                if i + 1 < len(group) and arg in {"-e", "--expression"}:
                    expressions.append(group[i + 1])
                i += 2
                continue
            if arg.startswith("--expression="):
                expressions.append(arg.split("=", 1)[1])
            elif arg.startswith("-e") and len(arg) > 2:
                expressions.append(arg[2:])
            elif arg == "--":
                positional.extend(group[i + 1:])
                break
            elif not arg.startswith("-"):
                positional.append(arg)
            i += 1
        if not expressions and positional and not any(
                arg in {"-f", "--file"} or arg.startswith(("--file=", "-f")) for arg in group[1:]):
            expressions.append(positional[0])
        for expression in expressions:
            found.update(_sed_program_addresses(expression))
    return found


def sed_address_audit(records: list[dict]) -> dict:
    rows = collections.defaultdict(set)
    counts = collections.Counter()
    shell_tools = {"Bash", "bash", "shell", "exec_command", "terminal", "run_command"}
    for row, record in enumerate(records):
        gold = set(record["gold_command_indices"])
        for command in commands(record):
            if command["n"] not in gold or command["tool"] not in shell_tools:
                continue
            for value in sed_line_addresses(command["body"]):
                rows[value].add(row)
                counts[value] += 1
    rules = [{"address": value, "gold_commands": counts[value], "gold_rows": len(indices),
              "gold_row_ids": [records[index]["id"] for index in sorted(indices)]}
             for value, indices in sorted(rows.items())]
    violations = [rule for rule in rules if rule["gold_rows"] >= 3]
    return {"status": "FAIL" if violations else "PASS", "minimum_gold_rows_inclusive": 3,
            "counting": "distinct gold trajectories; each absolute range endpoint, excluding interior lines",
            "rules": rules, "violations": violations}


def lexical_audit(records: list[dict]) -> dict:
    r"""Screen literal command-presence rules, excluding results and narration.

    Tokens retain case and underscores, as specified by ``re.split(r'\W+')``.
    Bigrams are adjacent entries in the length >=4 token sequence. Repetition
    within a command contributes one hit; multiple gold commands in one row
    still contribute only one row to the coverage gate. Precision is the number
    of matching gold commands divided by all matching commands. The original
    >10%-rows / >0.3-precision gate fails; >=5-rows / >=0.9-precision is a
    warning. Integer comparisons preserve their strict/inclusive bounds.
    """
    if not records:
        raise ValueError("empty dataset")
    gold_counts = [collections.Counter(), collections.Counter()]
    other_counts = [collections.Counter(), collections.Counter()]
    gold_rows = [collections.defaultdict(set), collections.defaultdict(set)]
    for row, record in enumerate(records):
        gold = set(record["gold_command_indices"])
        for command in commands(record):
            tokens = [token for token in re.split(r"\W+", command["body"]) if len(token) >= 4]
            terms = (set(tokens), set(zip(tokens, tokens[1:])))
            for order, present in enumerate(terms):
                if command["n"] in gold:
                    gold_counts[order].update(present)
                    for term in present:
                        gold_rows[order][term].add(row)
                else:
                    other_counts[order].update(present)

    results, violations, warnings = {}, [], []
    for order, name in enumerate(("tokens", "bigrams")):
        covered, repeated, failed, warned = [], [], [], []
        for term, rows in gold_rows[order].items():
            broad_coverage = len(rows) * 10 > len(records)
            repeated_coverage = len(rows) >= 5
            if not (broad_coverage or repeated_coverage):
                continue
            positives = gold_counts[order][term]
            negatives = other_counts[order][term]
            rule = {"term": term if order == 0 else list(term),
                    "gold_commands": positives, "other_commands": negatives,
                    "gold_rows": len(rows), "gold_row_fraction": len(rows) / len(records),
                    "precision": positives / (positives + negatives)}
            if broad_coverage:
                covered.append(rule)
            if repeated_coverage:
                repeated.append(rule)
            conditions = []
            if broad_coverage and positives * 10 > 3 * (positives + negatives):
                conditions.append("gold_row_fraction > 0.1 and precision > 0.3")
            if repeated_coverage and positives * 10 >= 9 * (positives + negatives):
                warned.append(dict(rule, triggered_conditions=["gold_rows >= 5 and precision >= 0.9"]))
            if conditions:
                failed.append(dict(rule, triggered_conditions=conditions))
        for rules in (covered, repeated, failed, warned):
            rules.sort(key=lambda rule: (-rule["precision"], -rule["gold_rows"], rule["term"]))
        violations.extend(dict(rule, kind=name) for rule in failed)
        warnings.extend(dict(rule, kind=name) for rule in warned)
        results[name] = {"rules_searched": len(gold_counts[order].keys() | other_counts[order].keys()),
                         "gold_vocabulary": len(gold_counts[order]),
                         "other_vocabulary": len(other_counts[order]),
                         "rules_above_10_percent_gold_rows": len(covered),
                         "maximum_precision_above_10_percent_gold_rows":
                             max((rule["precision"] for rule in covered), default=0.0),
                         "rules_at_least_5_gold_rows": len(repeated),
                         "maximum_precision_at_least_5_gold_rows":
                             max((rule["precision"] for rule in repeated), default=0.0),
                         "covered_rules": covered,
                         "repeated_rules": repeated,
                         "warnings": warned,
                         "violations": failed}
    sed_addresses = sed_address_audit(records)
    return {"status": "FAIL" if violations or sed_addresses["violations"] else "PASS",
            "tokenization": "case-sensitive re.split(r'\\W+', command body), length >=4; bigrams adjacent after filtering",
            "counting": "presence per command; gold row coverage deduplicated within each trajectory",
            "thresholds": {"minimum_gold_row_fraction_exclusive": 0.1,
                           "minimum_precision_exclusive": 0.3,
                           "minimum_gold_rows_inclusive": 5,
                           "minimum_high_precision_inclusive": 0.9,
                           "high_precision_action": "warning",
                           "minimum_shared_sed_address_gold_rows_inclusive": 3},
            **results, "violations": violations, "warnings": warnings,
            "sed_addresses": sed_addresses}


def audit(records: list[dict]) -> dict:
    if not records:
        raise ValueError("empty dataset")
    samples, gold_counts = extract(records)
    labels = [sample["gold"] for sample in samples]
    names = ("tool", "target_filename", "length", "relative_position", "has_result",
             "heredoc_or_inline_python", "heredoc", "inline_python", "result_length")
    errors, features, diagnostic_warnings = [], {}, []
    for name in names:
        categorical = name in {"tool", "target_filename"}
        if categorical:
            scores, insample, strongest = categorical_scores(samples, name)
            raw_auc = auc(scores, labels)
            primary_auc = max(raw_auc, 1 - raw_auc)
            values = {"auc": primary_auc, "auc_method": "leave_one_trajectory_out_category_rate",
                      "raw_auc": raw_auc,
                      "in_sample_category_rate_auc_diagnostic": auc(insample, labels),
                      "strongest_indicator_auc": strongest}
            if values['in_sample_category_rate_auc_diagnostic'] > .7 + 1e-12:
                diagnostic_warnings.append(
                    f"{name} optimistic in-sample category-rate AUC "
                    f"{values['in_sample_category_rate_auc_diagnostic']:.6f} exceeds 0.7; "
                    "the primary generalization gate uses leave-one-trajectory-out estimates")
        else:
            scores = [sample[name] for sample in samples]
            primary_auc = oriented_auc(scores, labels)
            values = {"auc": primary_auc, "auc_method": "orientation_free_numeric",
                      "raw_auc": auc(scores, labels)}
        values.update(best_rules(samples, name, gold_counts, categorical))
        if categorical:
            encoded_name = name + '_grouped_category_rate'
            encoded_samples = [dict(sample, **{encoded_name: score}) for sample, score in zip(samples, scores)]
            encoded_rules = best_rules(encoded_samples, encoded_name, gold_counts, False)
            values['grouped_category_rate_rules'] = encoded_rules
            if encoded_rules['best_localization_rule']['localized_rows'] > values['best_localization_rule']['localized_rows']:
                values['best_localization_rule'] = encoded_rules['best_localization_rule']
            if encoded_rules['best_f1_rule']['micro_f1'] > values['best_f1_rule']['micro_f1']:
                values['best_f1_rule'] = encoded_rules['best_f1_rule']
            if encoded_rules['best_precision_rule']['precision'] > values['best_precision_rule']['precision']:
                values['best_precision_rule'] = encoded_rules['best_precision_rule']
        values["gold_median"] = statistics.median(s[name] for s in samples if s["gold"]) if not categorical else None
        values["other_median"] = statistics.median(s[name] for s in samples if not s["gold"]) if not categorical else None
        if primary_auc > 0.7 + 1e-12:
            errors.append(f"{name} AUC {primary_auc:.6f} > 0.7")
        localized = values["best_localization_rule"]["localized_row_fraction"]
        if localized > 0.10 + 1e-12:
            errors.append(f"{name} rule localizes {localized:.2%} of rows > 10%: "
                          + values["best_localization_rule"]["rule"])
        features[name] = values
    lexical = lexical_audit(records)
    for rule in lexical["violations"]:
        errors.append(f"lexical {rule['kind']} {rule['term']!r}: "
                      f"{rule['gold_rows']} gold rows ({rule['gold_row_fraction']:.2%}), "
                      f"precision {rule['precision']:.6f}; " + "; ".join(rule["triggered_conditions"]))
    for rule in lexical["sed_addresses"]["violations"]:
        errors.append(f"sed line address {rule['address']}: {rule['gold_rows']} gold rows >= 3")
    return {"status": "FAIL" if errors else "PASS", "rows": len(records), "commands": len(samples),
            "gold_commands": sum(labels), "base_rate": sum(labels) / len(samples),
            "localization_definition": "per-row command F1 >= 0.5",
            "thresholds": {"maximum_auc": 0.7, "maximum_localized_row_fraction": 0.1},
            "categorical_auc_note": "Primary category-rate estimates exclude every command in the scored trajectory. In-sample AUC is an optimistic memorization diagnostic; equality and inequality rules are exhaustively evaluated on all rows.",
            "features": features, "lexical": lexical,
            "diagnostic_warnings": diagnostic_warnings, "errors": errors}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    try:
        report = audit(read_jsonl(args.records))
    except (OSError, ValueError, KeyError) as exc:
        report = {"status": "FAIL", "errors": [str(exc)]}
    text = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)
    print(text)
    if args.json:
        args.json.write_text(text + "\n")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
