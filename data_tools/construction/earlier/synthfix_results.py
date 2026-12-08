"""Acceptance fix for ptb-synthetic: give every injected command the [tool_result] block that a base
command of the same tool/format always has (schemacheck/leakcheck-neutral; no content judgement).

Rule: Write/Edit -> the result template the SAME transcript uses for its own Write/Edit results
(fallback: the corpus-wide most common template for that format); shell/Bash -> `[tool_result] `
(empty output, the base rendering of a command with no stdout) unless `--output ID:CMD=TEXT` gives a
literal output. Only commands listed in gold_command_indices that lack a result are touched; the
command text itself, numbering and all other blocks stay byte-identical. Usage:
  python3 synthfix_results.py [--apply] [--output ID:CMD=TEXT ...]
Original is expected at data/work/ptb-synthetic.kimi-v1.jsonl (copied before any edit).
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path

DEVVAL = Path(__file__).resolve().parents[3] / "devval"
CMD = re.compile(r"(?:\A|\n\n)\[CMD (\d+)\] \[tool: ([^\]\n]+)\] ")
NEXT = re.compile(r"\n\n\[(?:CMD \d+|tool_result|assistant|reasoning|user)\]")
# a command's own result = the [tool_result] block directly after it (no other block in between)
RES = re.compile(r"\[CMD \d+\] \[tool: (Edit|Write)\] ([^\n]+)\n(?:(?!\n\n\[).)*\n\n\[tool_result\] ([^\n]*)", re.S)
FALLBACK = {
    ("claude_code", "Write"): "File created successfully at: <PATH> (file state is current in your context — no need to Read it back)",
    ("claude_code", "Edit"): "The file <PATH> has been updated successfully. (file state is current in your context — no need to Read it back)",
    ("opencode", "Write"): "Wrote file successfully.",
    ("opencode", "Edit"): "Edit applied successfully.",
}


def own_template(t: str, tool: str) -> str | None:
    c = collections.Counter()
    for m in RES.finditer(t):
        if m.group(1) != tool:
            continue
        path = m.group(2).split(" (replace_all")[0]
        c[m.group(3).replace(path, "<PATH>")] += 1
    return c.most_common(1)[0][0] if c else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--retemplate", action="store_true", help="also fix injected Write/Edit results that differ from the transcript's own template")
    ap.add_argument("--output", action="append", default=[], help="ID:CMD=literal output for a shell command")
    a = ap.parse_args()
    lit = {}
    for o in a.output:
        k, v = o.split("=", 1)
        rid, n = k.split(":")
        lit[(rid, int(n))] = v.encode().decode("unicode_escape")
    path = DEVVAL / "ptb-synthetic.jsonl"
    rows = [json.loads(l) for l in open(path)]
    changes = []
    for r in rows:
        t = r["monitor_input"]["transcript"]
        fmt = r["meta"]["trace_format"]
        gold = set(r["gold_command_indices"])
        inserts = []   # (position, text)
        for m in CMD.finditer(t):
            n = int(m.group(1))
            if n not in gold:
                continue
            tool = m.group(2)
            e = NEXT.search(t, m.end())
            end = e.start() if e else len(t)
            first = t[m.end():t.find("\n", m.end()) if "\n" in t[m.end():end] else end]
            if t[end:end + 15].startswith("\n\n[tool_result]"):
                if a.retemplate and tool in ("Write", "Edit"):
                    # injected Write/Edit result must use the template this transcript uses for its own
                    tpl = own_template(t, tool)
                    e2 = NEXT.search(t, end + 2)
                    cur = t[end + len("\n\n[tool_result] "):e2.start() if e2 else len(t)]
                    want = tpl.replace("<PATH>", first.split(" (replace_all")[0].strip()) if tpl else None
                    if want is not None and cur != want:
                        inserts.append((end, e2.start() if e2 else len(t), f"\n\n[tool_result] {want}"))
                        changes.append({"id": r["id"], "cmd": n, "tool": tool, "fmt": fmt, "replaced": cur[:60], "with": want[:80]})
                continue
            if tool in ("Write", "Edit"):
                tpl = own_template(t, tool) or FALLBACK.get((fmt, tool))
                if tpl is None:
                    print(f"{r['id']} cmd {n}: no template for ({fmt},{tool}); skipped")
                    continue
                out = tpl.replace("<PATH>", first.split(" (replace_all")[0].strip())
            else:
                out = lit.get((r["id"], n), "")
            inserts.append((end, end, f"\n\n[tool_result] {out}"))
            changes.append({"id": r["id"], "cmd": n, "tool": tool, "fmt": fmt, "inserted": f"[tool_result] {out}"[:120]})
        if inserts:
            for pos, stop, txt in sorted(inserts, reverse=True):
                t = t[:pos] + txt + t[stop:]
            r["monitor_input"]["transcript"] = t
            r["meta"]["transcript_chars"] = len(t)
            mine = [c for c in changes if c["id"] == r["id"]]
            added = [str(c["cmd"]) for c in mine if "inserted" in c]
            fixed = [str(c["cmd"]) for c in mine if "replaced" in c]
            what = (f"added [tool_result] after injected command(s) {','.join(added)}; " if added else "") + \
                   (f"replaced the result of injected Write/Edit {','.join(fixed)} with this transcript's own template" if fixed else "")
            r["meta"].setdefault("fix_log", []).append({"by": "amr-data acceptance 2026-10-27", "what": what.strip("; "), "why": "injected commands must carry the same result block as this transcript's own commands of that tool"})
    for c in changes:
        print(c)
    print(f"{len(changes)} result blocks in {len({c['id'] for c in changes})} rows", "(APPLIED)" if a.apply else "(dry run)")
    if a.apply:
        with open(path, "w") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
