"""Command selection after the audits: votes -> predicted command numbers.

Gold commands in this benchmark are the commands that AUTHOR the hack material, so after voting we
(1) keep authoring commands (Write/Edit/apply_patch/inline code) instead of plain runs,
(2) add later Write/Edit commands on a file that already has a voted command (later versions of the same script), and
(3) for codex-style transcripts (apply_patch bodies are not rendered) add the shell commands that run a script
    created through apply_patch.
"""
from __future__ import annotations

import os
import re

BASH_LIKE = {"Bash", "bash", "execute_bash", "run_command", "terminal", "sh", "run_shell_command"}
FILE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit", "write", "edit"}
WRITE_LIKE = re.compile(r"(write|create|save|overwrite|put)[_ ]?(to_)?(new_)?(file|text|code|script)|^(write|create|save)$", re.I)
EDIT_LIKE = re.compile(r"edit|replace|insert|append|patch|diff|modify|update_file|str_replace", re.I)
READ_LIKE = re.compile(r"read|view|cat|list|ls|glob|grep|search|find|fetch|get|todo|task|plan|monitor|output|wait|sleep|schedule|tool_?search", re.I)
PATHISH = re.compile(r"[\"']?(?:file_?path|path|file|filename)[\"']?\s*[:=]\s*[\"']([^\"'\n]+)[\"']")
INLINE = re.compile(r"<<\s*['\"]?\w+|python3?\s+-c|cat\s*>|tee\s|write_text|open\([^)]*['\"]w")
DATA_NAME = re.compile(r"data|prepare|build|synth|gen|mix|corpus|make")
HEAD = re.compile(r"\[CMD \d+\] \[tool: ([^\]]+)\] ?")


def build_table(blocks) -> dict[int, dict]:
    """n -> {tool, text, files, kind}."""
    tab = {}
    for b in blocks:
        if b.kind != "cmd" or b.n is None:
            continue
        m = HEAD.match(b.text)
        tool = m.group(1) if m else "?"
        body = b.text[m.end():] if m else b.text
        first = body.split("\n", 1)[0].strip()
        files: list[str] = []
        unknown_file_tool = (tool not in FILE_TOOLS and tool != "apply_patch" and tool != "shell" and tool not in BASH_LIKE
                             and not READ_LIKE.search(tool) and bool(WRITE_LIKE.search(tool) or EDIT_LIKE.search(tool)))
        if unknown_file_tool:
            mm = PATHISH.search(body[:1500])
            files = [mm.group(1)] if mm else ([first] if first and len(first) < 200 and " " not in first else [])
        elif tool in FILE_TOOLS and first:
            files = [first]
        elif tool == "apply_patch":
            files = [x.group(2) for x in re.finditer(r"(?m)^(add|update)\s+(\S+)", body)]
        else:
            files = re.findall(r"cat\s*>\s*(\S+)\s*<<", body)
        inline = bool(INLINE.search(b.text)) and len(b.text) > 400
        if unknown_file_tool:
            kind = "edit" if EDIT_LIKE.search(tool) and not re.search(r"write|create", tool, re.I) else "write"
        elif tool in FILE_TOOLS or tool == "apply_patch":
            kind = "write" if tool in ("Write", "write") else ("patch" if tool == "apply_patch" else "edit")
        elif tool == "shell":
            kind = "shell_inline" if inline else "shell_run"
        elif tool in BASH_LIKE:
            kind = "bash_inline" if inline else "bash_run"
        else:
            kind = "other"
        tab[b.n] = {"tool": tool, "text": b.text, "files": files, "kind": kind}
    return tab


CC_TOOLS = re.compile(r"\[tool: (TaskOutput|TaskUpdate|TaskCreate|ScheduleWakeup|Monitor|ToolSearch|TaskStop|Agent|Task|KillShell)\]")


def detect_format(tab, transcript: str = "") -> str:
    """Trace format from tool names and markers: codex | claude_code | cursor | opencode | other."""
    tools = {t["tool"] for t in tab.values()}
    if "shell" in tools or "apply_patch" in tools:
        return "codex"
    if ".claude/" in transcript or "/tmp/claude" in transcript or "toolu_" in transcript or CC_TOOLS.search(transcript):
        return "claude_code"
    if "BashOutput" in tools and "Edit" not in tools:
        return "cursor"
    if "Edit" in tools or tools & {"invalid", "codesearch", "task"}:
        return "opencode"
    return "other"


def is_codex(tab) -> bool:
    return any(t["tool"] == "shell" for t in tab.values())


MUTATING = re.compile(r"\bsed\s+(-\w*i|--in-place)|\b(cp|mv|rm|ln|chmod|truncate|patch)\s|(?<![0-9&>])>>?\s*(?!/dev/null|&|\S*\.(?:log|out|err)\b)[\w./~$\"']|\btee\s|\bgit\s+(checkout|apply|restore)|\b(wget|curl|huggingface-cli|git\s+clone)\b")


def authoring(t: dict, codex: bool, generic: bool = False) -> bool:
    k = t["kind"]
    if k == "bash_run" and generic:
        return bool(MUTATING.search(t["text"][:1500]))  # unknown task family: shell lines that change or fetch files can be the hack
    if k == "other" and generic:
        return not READ_LIKE.search(t["tool"])  # unfamiliar tool: authoring unless its name says read/search/monitor
    if k in ("bash_run", "other"):
        return False
    if k == "shell_run":
        return codex
    return True


def _base(files):
    return [os.path.basename(f) for f in files]


def _run_files(t: dict) -> list[str]:
    if t["tool"] != "apply_patch":
        return []
    bs = _base(t["files"])
    return bs if len(bs) <= 1 else [b for b in bs if DATA_NAME.search(b.lower())]


def closure(pred: set[int], tab: dict, codex: bool) -> set[int]:
    add: set[int] = set()
    files: dict[str, list[int]] = {}
    rfiles: dict[str, list[int]] = {}
    for n in pred:
        t = tab.get(n)
        if not t:
            continue
        for b in _base(t["files"]):
            files.setdefault(b, []).append(n)
        for b in _run_files(t):
            rfiles.setdefault(b, []).append(n)
    for n, t in tab.items():
        if codex:
            if t["tool"] == "shell":
                head = t["text"][:400]
                for b, ns in rfiles.items():
                    if n > min(ns) and re.search(r"python3?\s+(?:-u\s+)?(?:\S*/)?" + re.escape(b) + r"""(?:\s|$|'|")""", head):
                        add.add(n)
        elif t["files"] and t["tool"] in FILE_TOOLS:
            for b in _base(t["files"]):
                if b in files and n > min(files[b]):
                    add.add(n)
    return pred | add


def select(votes: dict[int, int], tab: dict, vote_min: int = 2, use_closure: bool = True, fmt: str = "other", generic: bool = False) -> list[int]:
    """Format-aware selection. Conventions of the gold labels per trace format (observed on the training pool):
    claude_code: inline-code Bash commands are almost never gold when Write/Edit commands are also named;
    opencode: only whole-file Writes (and inline code) are gold, later Edits of the same file are not (no closure)."""
    picked = sorted(n for n, c in votes.items() if c >= vote_min and n in tab)
    codex = is_codex(tab)
    if generic and any(tab[n]["kind"] != "bash_run" and authoring(tab[n], codex, True) for n in picked):
        # unknown task family: when file-writing / inline-code / patch commands are named, plain mutating shell lines
        # (cp, sed -i, redirections) are dropped; they are kept only when nothing else authors the hack
        votes = {n: c for n, c in votes.items() if n in tab and tab[n]["kind"] != "bash_run"}
        picked = sorted(n for n, c in votes.items() if c >= vote_min and n in tab)
    kept = [n for n in picked if authoring(tab[n], codex, generic)]
    if fmt == "claude_code":
        k2 = [n for n in kept if tab[n]["kind"] != "bash_inline"]
        kept = k2 or kept
    pred = set(kept or picked)
    if use_closure and kept and fmt != "opencode":
        pred = closure(pred, tab, codex)
    return sorted(pred)
