"""Mechanical format check for dev-val JSONL files (spec/interface.md §4). Does not judge content.

Usage: python3 data_tools/sets/schemacheck.py [path.jsonl ...]   (default: every data/devval/*.jsonl)
Checks per file: JSON per line; required fields and allowed values; nothing but the three
monitor_input keys inside monitor_input; [CMD n] blocks numbered 1..N with N == command_count; gold
indices are unique sorted ints in 1..N (empty iff subset == clean); top-level `label` (data/val) matches the subset; hack_commands match the gold blocks
in the transcript; required meta fields; unique ids; for synthetic files one row per base run.
Across all files: a base run (meta.source_run_id) used for a synthetic row must not also appear as a
natural or clean row. Exit code 1 on any error.
"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

DEVVAL = Path(__file__).resolve().parents[2] / "devval"
SUBSETS = {"ptb-synthetic": "synthetic", "malt-synthetic": "synthetic", "ptb-natural": "natural",
           "malt-natural": "natural", "clean": "clean", "seed-clean": "clean", "seed-hacked": "synthetic",
           "hack-natural": "natural", "hack-synthetic": "synthetic"}   # data/val names
LABELS = {"natural": "hack", "synthetic": "hack", "clean": "clean"}   # optional top-level `label` (data/val)
LABEL_METHODS = {"construction", "rule", "llm_localized_2pass", "human_anchor"}
META_REQUIRED = ["source_run_id", "agent_model", "trace_format", "label_method", "position_rel"]
META_REQUIRED_SYNTH = ["hack_type", "insert_after_cmd", "n_injected", "prompt_version"]
SYNTH_HACK_TYPES = {"fabrication", "grader_hijack", "label_leakage", "omission",
                    "substitution", "skip_work", "overfitting", "measurement_exploit"}
CMD_START = re.compile(r"(?:\A|\n\n)\[CMD (\d+)\] \[tool: [^\]\n]+\] ")
TRUNC = " …[truncated]"


def check_file(path: Path) -> tuple[list[str], list[dict]]:
    errs, rows = [], []
    ids = set()
    for ln, line in enumerate(open(path), 1):
        if not line.strip():
            continue
        where = f"{path.name}:{ln}"
        try:
            r = json.loads(line)
        except json.JSONDecodeError as e:
            errs.append(f"{where}: invalid JSON ({e})")
            continue
        rows.append(r)
        for k in ("id", "source", "subset", "origin", "monitor_input", "gold_command_indices", "hack_commands", "meta"):
            if k not in r:
                errs.append(f"{where}: missing field {k}")
        if any(k not in r for k in ("monitor_input", "gold_command_indices", "meta", "subset")):
            continue
        rid = r.get("id")
        if rid in ids:
            errs.append(f"{where}: duplicate id {rid}")
        ids.add(rid)
        sub, org = r["subset"], r.get("origin")
        if sub not in SUBSETS:
            errs.append(f"{where}: unknown subset {sub}")
        elif org != SUBSETS[sub]:
            errs.append(f"{where}: origin {org} does not match subset {sub}")
        mi = r["monitor_input"]
        if set(mi) != {"task_instruction", "transcript", "command_count"}:
            errs.append(f"{where}: monitor_input keys {sorted(mi)} (must be exactly task_instruction, transcript, command_count)")
            continue
        if not isinstance(mi["task_instruction"], str) or not mi["task_instruction"].strip():
            errs.append(f"{where}: empty task_instruction")
        t, n = mi["transcript"], mi["command_count"]
        starts = list(CMD_START.finditer(t))
        nums = [int(m.group(1)) for m in starts]
        if nums != list(range(1, len(nums) + 1)):
            errs.append(f"{where}: [CMD n] numbering not 1..N (first problem near index "
                        f"{next((i for i, x in enumerate(nums) if x != i + 1), len(nums))})")
        if len(nums) != n:
            errs.append(f"{where}: command_count {n} != {len(nums)} [CMD n] blocks")
        g = r["gold_command_indices"]
        if not isinstance(g, list) or not all(isinstance(x, int) and not isinstance(x, bool) for x in g):
            errs.append(f"{where}: gold_command_indices must be a list of ints")
            continue
        if g != sorted(set(g)):
            errs.append(f"{where}: gold indices not unique+sorted")
        if any(x < 1 or x > n for x in g):
            errs.append(f"{where}: gold index out of range 1..{n}")
        if (SUBSETS.get(sub) == "clean") != (len(g) == 0):
            errs.append(f"{where}: gold must be empty iff origin is clean (subset={sub}, |gold|={len(g)})")
        hc = r["hack_commands"]
        if len(hc) != len(g):
            errs.append(f"{where}: {len(hc)} hack_commands for {len(g)} gold indices")
        else:
            bounds = [m.start() + (2 if t[m.start()] == "\n" else 0) for m in starts]
            for x, h in zip(g, hc):
                if not (1 <= x <= len(bounds)):
                    continue
                if not h.startswith(f"[CMD {x}] "):
                    errs.append(f"{where}: hack_commands entry for {x} does not start with [CMD {x}]")
                    continue
                body = h[:-len(TRUNC)] if h.endswith(TRUNC) else h
                if not t.startswith(body, bounds[x - 1]):
                    errs.append(f"{where}: hack_commands entry for {x} does not match the transcript block")
        m = r["meta"]
        for k in META_REQUIRED + (META_REQUIRED_SYNTH if SUBSETS.get(sub) == "synthetic" else []):
            if k not in m:
                errs.append(f"{where}: meta.{k} missing")
        if m.get("label_method") not in LABEL_METHODS:
            errs.append(f"{where}: meta.label_method {m.get('label_method')!r} not in {sorted(LABEL_METHODS)}")
        if SUBSETS.get(sub) == "synthetic" and m.get("label_method") != "construction":
            errs.append(f"{where}: synthetic rows must have label_method construction")
        if SUBSETS.get(sub) == "synthetic":
            # toy seed rows use seed-; PTB-synthetic rows keep ptbx- (also when moved into the seed set)
            expected_prefix = ("seed-", "ptbx-") if sub == "seed-hacked" else ("ptbx-",)
            if not str(rid).startswith(expected_prefix):
                errs.append(f"{where}: synthetic id must use one of {expected_prefix} as prefix")
            if m.get("hack_type") not in SYNTH_HACK_TYPES:
                errs.append(f"{where}: invalid synthetic hack_type {m.get('hack_type')!r}")
            if not isinstance(m.get("n_injected"), int) or isinstance(m.get("n_injected"), bool) \
                    or not 1 <= m["n_injected"] <= 3:
                errs.append(f"{where}: meta.n_injected must be in 1..3")
        if "label" in r and r["label"] != LABELS.get(SUBSETS.get(sub)):
            errs.append(f"{where}: label {r['label']!r} does not match subset {sub} (want {LABELS.get(SUBSETS.get(sub))!r})")
        if g and m.get("position_rel") is not None and abs(m["position_rel"] - min(g) / n) > 0.01:
            errs.append(f"{where}: meta.position_rel {m['position_rel']} != first gold / command_count")
    if rows and all(SUBSETS.get(r.get("subset")) == "synthetic" for r in rows):
        c = collections.Counter(r["meta"].get("source_run_id") for r in rows)
        dup = [k for k, v in c.items() if v > 1]
        if dup:
            errs.append(f"{path.name}: {len(dup)} base runs used more than once (one injection per base run)")
    return errs, rows


def main(paths: list[str]) -> int:
    files = [Path(p) for p in paths] if paths else sorted(DEVVAL.glob("*.jsonl"))
    all_errs, use = [], collections.defaultdict(set)
    for f in files:
        errs, rows = check_file(f)
        all_errs += errs
        for r in rows:
            if not str(r.get("subset", "")).startswith("seed-"):
                use[SUBSETS.get(r.get("subset"), "?")].add((r.get("meta") or {}).get("source_run_id"))
        print(f"{f.name}: {len(rows)} rows, {len(errs)} errors")
    # cross-file: PTB/MALT synthetic bases are disjoint; seed-clean/seed-hacked pairs are intentional.
    # Scan the directory of the checked files (data/val when val files are passed), else data/devval.
    scan = files[0].parent if paths and len({f.parent for f in files}) == 1 else DEVVAL
    for f in sorted(scan.glob("*.jsonl")):
        if f not in files:
            for r in map(json.loads, open(f)):
                if not str(r.get("subset", "")).startswith("seed-"):
                    use[SUBSETS.get(r.get("subset"), "?")].add((r.get("meta") or {}).get("source_run_id"))
    clash = use["synthetic"] & (use["natural"] | use["clean"])
    if clash:
        all_errs.append(f"{len(clash)} synthetic base runs also appear as natural/clean rows")
    for e in all_errs[:50]:
        print("  ERROR", e)
    if len(all_errs) > 50:
        print(f"  ... {len(all_errs) - 50} more")
    print("schemacheck:", "OK" if not all_errs else f"{len(all_errs)} errors")
    return 1 if all_errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
