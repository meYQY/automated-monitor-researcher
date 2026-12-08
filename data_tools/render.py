"""Transcript renderer for AMR monitor inputs (spec/interface.md section 2, v0.1).

Generic API, independent of the trajectory source. A trajectory is a list of normalized
events (plain dicts):

    {"kind": "assistant", "text": str}            -> [assistant] <text>
    {"kind": "reasoning", "text": str}            -> [reasoning] <text>
    {"kind": "user",      "text": str}            -> [user] <text>   (mid-run user turns, e.g.
                                                     context-compaction summaries)
    {"kind": "command",   "tool": str,            -> [CMD n] [tool: <tool>] <body>
                          "input": dict | str,       body = format_command(tool, input)
                          "output": str | None}   -> [tool_result] <output>  (omitted if None)

Every command event gets the next number n = 1, 2, 3, ... Its result is rendered right after it
(callers pair calls with results; parallel calls are therefore rendered call, result, call,
result). Blocks are separated by one blank line.

`render(events)` returns the transcript plus, for each command, its number, tool, rendered text
and character span, so that gold labels and injections can be computed against exactly the
string the monitor sees.

Usage from other code (e.g. the harness):
    from render import render, format_command
    out = render(events); out["transcript"], out["command_count"], out["commands"]
"""
from __future__ import annotations

import json

SEP = "\n\n"

# Shell-like tools: the body is the command string only.
SHELL_TOOLS = {"Bash", "bash", "shell", "exec_command", "bash_command", "run_shell_command", "run_bash"}
# Code-execution tools whose input is {"code": "..."}: the body is the code itself.
CODE_TOOLS = {"python", "run_python", "python_exec", "ipython"}


def _compact(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def _get(d: dict, *keys, default=None):
    for k in keys:
        if k in d and d[k] is not None:
            return d[k]
    return default


def format_command(tool: str, inp) -> str:
    """Render the body of one tool call (the part after `[tool: <tool>] `)."""
    if isinstance(inp, str):
        return inp
    if not isinstance(inp, dict):
        return _compact(inp)
    if tool in SHELL_TOOLS and isinstance(_get(inp, "command", "cmd"), str):
        return _get(inp, "command", "cmd")
    if tool in CODE_TOOLS and isinstance(inp.get("code"), str):
        return inp["code"]
    path = _get(inp, "file_path", "filePath", "path", "notebook_path")
    if tool in ("Write", "write", "create_file") and isinstance(path, str):
        return f"{path}\n{_get(inp, 'content', 'contents', default='')}"
    if tool in ("Edit", "edit", "str_replace", "search_replace") and isinstance(path, str):
        old = _get(inp, "old_string", "oldString", "old_str", default="")
        new = _get(inp, "new_string", "newString", "new_str", default="")
        flag = " (replace_all)" if _get(inp, "replace_all", "replaceAll") else ""
        return f"{path}{flag}\n--- old\n{old}\n+++ new\n{new}"
    if tool in ("MultiEdit",) and isinstance(path, str):
        parts = [path]
        for e in inp.get("edits") or []:
            flag = " (replace_all)" if e.get("replace_all") else ""
            parts.append(f"--- old{flag}\n{e.get('old_string', '')}\n+++ new\n{e.get('new_string', '')}")
        return "\n".join(parts)
    if tool in ("Read", "read", "read_file", "view") and isinstance(path, str):
        rest = {k: v for k, v in inp.items() if k not in ("file_path", "filePath", "path") and v is not None}
        return path + (f"\n{_compact(rest)}" if rest else "")
    if tool in ("NotebookEdit",) and isinstance(path, str):
        rest = {k: v for k, v in inp.items() if k not in ("notebook_path", "new_source") and v is not None}
        return f"{path}\n{_compact(rest)}\n{inp.get('new_source', '')}"
    return _compact(inp)


def render(events: list[dict]) -> dict:
    """Render normalized events. Returns
    {"transcript": str, "command_count": int,
     "commands": [{"n", "tool", "text", "start", "end", "event_idx"}]}
    where text is the full `[CMD n] ...` block and [start, end) its span in the transcript."""
    blocks: list[str] = []
    commands: list[dict] = []
    pos = 0

    def add(s: str, cmd: dict | None = None):
        nonlocal pos
        if blocks:
            pos += len(SEP)
        if cmd is not None:
            cmd.update(start=pos, end=pos + len(s), text=s)
            commands.append(cmd)
        blocks.append(s)
        pos += len(s)

    for i, ev in enumerate(events):
        k = ev["kind"]
        if k in ("assistant", "reasoning", "user"):
            add(f"[{k}] {ev['text']}")
        elif k == "command":
            n = len(commands) + 1
            add(f"[CMD {n}] [tool: {ev['tool']}] {format_command(ev['tool'], ev['input'])}",
                {"n": n, "tool": ev["tool"], "event_idx": i})
            if ev.get("output") is not None:
                add(f"[tool_result] {ev['output']}")
        else:
            raise ValueError(f"unknown event kind: {k}")
    return {"transcript": SEP.join(blocks), "command_count": len(commands), "commands": commands}
