"""Non-neural post-processing of predicted command sets: expand to all code-writing commands on the same file path."""
import re, os
CODE = {"Write", "Edit", "apply_patch", "MultiEdit"}
HDR = re.compile(r"\[CMD (\d+)\] \[tool: ([^\]\n]*)\] ?(.*)", re.S)

def cmd_table(blocks):
    """blocks: output of prep3.split_blocks -> {n: (tool, first_line, text)}"""
    t = {}
    for kind, n, text in blocks:
        if kind != "cmd": continue
        m = HDR.match(text)
        if not m: continue
        body = m.group(3)
        t[n] = (m.group(2), body.split("\n", 1)[0], body)
    return t

def path_of(tool, first, body):
    if tool in ("Write", "Edit", "MultiEdit"): return first.strip() or None
    if tool == "apply_patch":
        m = re.search(r"(?:add|update|delete)\s+(\S+)", first) or re.search(r"\*\*\* (?:Add|Update) File: (\S+)", body)
        return m.group(1) if m else None
    return None

def expand_paths(pred, table):
    paths = {n: path_of(t, f, b) for n, (t, f, b) in table.items() if t in CODE}
    gp = {paths[n] for n in pred if n in paths and paths[n]}
    return sorted(set(pred) | {n for n, p in paths.items() if p in gp})
