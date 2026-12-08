"""Transcript compression: keep every [CMD n] header and numbering, clip bulky bodies.
Pure python, no model. Token estimates use chars/3.6 (code-heavy text)."""
from __future__ import annotations
import re

CMD_RE = re.compile(r"^\[CMD (\d+)\] \[tool: ([^\]\n]*)\] ?", re.S)
FILE_TOOLS = {"Write", "Edit", "MultiEdit", "apply_patch", "write", "edit", "create_file", "str_replace", "NotebookEdit"}
QUIET_TOOLS = {"TodoWrite", "TaskCreate", "TaskUpdate", "TaskList", "TaskGet", "update_plan", "ScheduleWakeup",
               "ToolSearch", "TaskStop", "KillShell", "Monitor"}


def clip(s: str, n: int, head_frac: float = 0.6) -> str:
    if len(s) <= n:
        return s
    h = int(n * head_frac)
    t = n - h
    return f"{s[:h]}\n[... {len(s) - n} chars omitted ...]\n{s[len(s) - t:]}" if t > 0 else f"{s[:h]}\n[... {len(s) - h} chars omitted ...]"


def squeeze_code(s: str, n: int) -> str:
    """Clip long code/data bodies but keep structure: collapse long runs of near-identical literal lines."""
    if len(s) <= n:
        return s
    lines = s.split("\n")
    out, i = [], 0
    # drop very long single lines first
    lines = [l if len(l) <= 400 else l[:300] + f" [...{len(l) - 300} chars...]" for l in lines]
    s2 = "\n".join(lines)
    if len(s2) <= n:
        return s2
    return clip(s2, n, 0.65)


def compress_block(kind: str, text: str, limits: dict) -> str:
    if kind == "cmd":
        m = CMD_RE.match(text)
        tool = m.group(2) if m else ""
        if tool in QUIET_TOOLS:
            return clip(text, limits["quiet"])
        if tool in FILE_TOOLS:
            return squeeze_code(text, limits["file"])
        return squeeze_code(text, limits["bash"])
    if kind == "tool_result":
        return clip(text, limits["result"], 0.6)
    if kind in ("assistant", "reasoning"):
        return clip(text, limits["say"], 0.7)
    return clip(text, limits["other"], 0.6)


DEFAULT_LIMITS = {"quiet": 300, "file": 14000, "bash": 3500, "result": 900, "say": 2000, "other": 3000}
