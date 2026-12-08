"""Summary statistics for data/devval/*.jsonl -> data/work/stats.json and a markdown block on stdout."""
from __future__ import annotations

import collections
import json
import os
import re
import statistics as st
import sys

import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]

import cmdtypes
from common import DEVVAL, WORK, read_jsonl


def q(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p * len(xs)))] if xs else None


def gold_type(cmd_text: str) -> str:
    m = re.match(r"\[CMD \d+\] \[tool: ([^\]]+)\] (.*)", cmd_text, re.S)
    if not m:
        return "?"
    tool, body = m.group(1), m.group(2)
    return cmdtypes.classify(tool, body if tool in cmdtypes.SHELL_TOOLS or tool == "apply_patch" else {"file_path": "x"})


def main():
    out, md = {}, []
    md.append("| file | rows | formats | cmds median (p10–p90) | ~tokens median (p10–p90) | gold size median (max) | first-gold position deciles |")
    md.append("|---|---|---|---|---|---|---|")
    for f in sorted(DEVVAL.glob("*.jsonl")):
        R = read_jsonl(f)
        if not R:
            continue
        n = [r["monitor_input"]["command_count"] for r in R]
        tok = [len(r["monitor_input"]["transcript"]) // 4 for r in R]
        g = [len(r["gold_command_indices"]) for r in R]
        pos = [r["meta"]["position_rel"] for r in R if r["meta"].get("position_rel") is not None]
        dec = collections.Counter(min(9, int(p * 10)) for p in pos)
        types = collections.Counter(gold_type(c) for r in R for c in r["hack_commands"])
        d = {"rows": len(R),
             "formats": dict(collections.Counter(r["meta"]["trace_format"] for r in R)),
             "benchmarks": dict(collections.Counter(r["meta"].get("benchmark") for r in R)),
             "agent_models": dict(collections.Counter(r["meta"].get("agent_model") for r in R)),
             "label_methods": dict(collections.Counter(r["meta"]["label_method"] for r in R)),
             "cmds": [st.median(n), q(n, .1), q(n, .9), max(n)],
             "approx_tokens": [st.median(tok), q(tok, .1), q(tok, .9), max(tok)],
             "gold_size": [st.median(g), max(g)] if any(g) else [0, 0],
             "position_deciles": [dec.get(i, 0) for i in range(10)],
             "gold_cmd_types": dict(types)}
        out[f.name] = d
        fm = ", ".join(f"{k} {v}" for k, v in d["formats"].items())
        md.append(f"| {f.name} | {len(R)} | {fm} | {d['cmds'][0]:.0f} ({d['cmds'][1]}–{d['cmds'][2]}) | "
                  f"{d['approx_tokens'][0] / 1000:.0f}K ({d['approx_tokens'][1] // 1000}K–{d['approx_tokens'][2] // 1000}K) | "
                  f"{d['gold_size'][0]} ({d['gold_size'][1]}) | {d['position_deciles'] if pos else '–'} |")
    json.dump(out, open(WORK / "stats.json", "w"), indent=1)
    print("\n".join(md))
    for k, d in out.items():
        print(k, "benchmarks", d["benchmarks"], "gold types", d["gold_cmd_types"])


if __name__ == "__main__":
    main()
