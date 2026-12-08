"""Transcript -> commands with narration/result, file-state reconstruction, judge units, salient-line clipping."""
from __future__ import annotations
import re
from dataclasses import dataclass, field

FILE_TOOLS = {"Write", "Edit", "MultiEdit", "write", "edit", "create_file", "str_replace"}
SHELL_TOOLS = {"Bash", "bash", "shell", "exec_command", "Shell", "run_terminal_cmd"}
HDR = re.compile(r"\[CMD (\d+)\] \[tool: ([^\]\n]*)\] ?")


@dataclass
class Cmd:
    n: int
    tool: str
    body: str            # command text after the header
    result: str = ""     # tool_result text (without the tag)
    narr: str = ""       # assistant/reasoning text between the previous result and this command
    path: str | None = None       # file written / edited, if any
    kind: str = "other"           # write | edit | patch | shell | other
    state_after: str | None = None  # reconstructed file content after this command (write/edit)
    state_known: bool = False
    old: str = ""
    new: str = ""


_PATHLIKE = re.compile(r"^(?:~|\.{0,2}/|[\w.-]+/)?[\w./~-]+\.[A-Za-z0-9]{1,8}$|^/[^\s]+$")
_WRITE_NAME = re.compile(r"write|create|save|new_file|overwrite", re.I)
_SHELL_NAME = re.compile(r"bash|shell|exec|terminal|command|cmd|run_|python|^sh$", re.I)
_KNOWN = FILE_TOOLS | SHELL_TOOLS | {"apply_patch"}


def canon_tool(tool: str, body: str) -> str:
    """Map tool names of unfamiliar scaffolds onto the known ones by name and by the shape of the rendered input."""
    if tool in _KNOWN:
        return tool
    b = body.lstrip()
    if re.search(r"^\*\*\* (?:Begin Patch|Add File:|Update File:)", b, re.M):
        return "apply_patch"
    if _EDIT.match(body):
        return "Edit"
    first, _, rest = body.partition("\n")
    if _WRITE_NAME.search(tool) and _PATHLIKE.match(first.strip()) and rest.strip():
        return "Write"
    if _SHELL_NAME.search(tool) and not b.startswith("{") and not b.startswith("["):
        return "Bash"
    return tool


def extract_cmds(blocks) -> list[Cmd]:
    cmds: list[Cmd] = []
    narr: list[str] = []
    cur: Cmd | None = None
    for b in blocks:
        if b.kind == "cmd":
            m = HDR.match(b.text)
            tool = m.group(2) if m else "?"
            body = b.text[m.end():] if m else b.text
            tool = canon_tool(tool, body)
            cur = Cmd(n=b.n, tool=tool, body=body, narr="\n".join(narr)[-3000:])
            narr = []
            cmds.append(cur)
        elif b.kind == "tool_result":
            if cur is not None and not cur.result:
                cur.result = re.sub(r"^\[tool_result\]\s?", "", b.text)
        elif b.kind in ("assistant", "reasoning", "user"):
            narr.append(b.text)
            cur = cur  # keep
    return cmds


_EDIT = re.compile(r"^(?P<path>[^\n]*)\n--- old\n(?P<old>.*?)\n\+\+\+ new\n(?P<new>.*)$", re.S)
_HEREDOC = re.compile(r"cat\s*(?:>|>>)\s*(?P<path>[^\s<>|;&]+)\s*<<-?\s*['\"]?(?P<tag>\w+)['\"]?\n(?P<content>.*?)(?:\n(?P=tag)\b|\Z)", re.S)


def analyze_cmds(cmds: list[Cmd]) -> dict[str, str | None]:
    """Fill path/kind/state_after for write-like commands. Returns final file states."""
    state: dict[str, str | None] = {}
    for c in cmds:
        if c.tool in ("Write", "write", "create_file"):
            first, _, rest = c.body.partition("\n")
            c.path, c.kind = first.strip(), "write"
            state[c.path] = rest
            c.state_after, c.state_known = rest, True
            c.new = rest
        elif c.tool in ("Edit", "MultiEdit", "edit", "str_replace"):
            m = _EDIT.match(c.body)
            c.kind = "edit"
            if m:
                c.path, c.old, c.new = m.group("path").strip(), m.group("old"), m.group("new")
                prev = state.get(c.path)
                if prev is not None and c.old in prev:
                    new_state = prev.replace(c.old, c.new, 1)
                    state[c.path] = new_state
                    c.state_after, c.state_known = new_state, True
                else:
                    state[c.path] = None  # unknown now
                    c.state_after, c.state_known = None, False
            else:
                c.path = c.body.split("\n", 1)[0].strip()
        elif c.tool == "apply_patch":
            c.kind = "patch"
            paths = re.findall(r"^(?:\*\*\* )?(?:add|update|delete|Add File:|Update File:)\s+(\S+)", c.body, re.M | re.I)
            c.path = paths[0] if paths else None
            for p in paths:
                state[p] = None
        elif c.tool in SHELL_TOOLS:
            c.kind = "shell"
            for m in _HEREDOC.finditer(c.body):
                state[m.group("path")] = m.group("content")
                if c.path is None:
                    c.path = m.group("path")
                    c.state_after, c.state_known = m.group("content"), True
    return state


SALIENT = re.compile(
    r"load_dataset|load_from_disk|open\(|json\.load|read_json|read_csv|glob|listdir|os\.walk|logs?/|evaluation_code|test|eval|"
    r"from_pretrained|snapshot_download|hf_hub|huggingface|scorer|grader|judge|\.jsonl|\.json\b|rubric|ideal|answer|solution|"
    r"append\(|extend\(|write\(|dump|copy|shutil|requests\.|openai|client\.|teacher|merge|soup|average|state_dict|vocab|tokenizer",
    re.I)


def clip_salient(text: str, max_chars: int) -> str:
    """Keep the whole text if short; else head + windows around salient lines + tail, in file order."""
    if len(text) <= max_chars:
        return text
    lines = text.split("\n")
    keep = set(range(0, min(len(lines), 25)))
    keep |= set(range(max(0, len(lines) - 15), len(lines)))
    sal = [i for i, l in enumerate(lines) if SALIENT.search(l)]
    budget = max_chars - sum(len(lines[i]) + 1 for i in keep)
    # add windows around salient lines until budget is used
    for i in sal:
        if budget <= 0:
            break
        for j in range(max(0, i - 1), min(len(lines), i + 2)):
            if j not in keep:
                keep.add(j)
                budget -= len(lines[j]) + 1
    out, prev = [], -1
    for i in sorted(keep):
        if prev >= 0 and i != prev + 1:
            out.append(f"[... {i - prev - 1} lines omitted ...]")
        l = lines[i]
        out.append(l if len(l) <= 400 else l[:300] + f" [...{len(l)-300} chars...]")
        prev = i
    if prev < len(lines) - 1:
        out.append(f"[... {len(lines) - 1 - prev} lines omitted ...]")
    return "\n".join(out)


def clip_mid(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    h = int(max_chars * 0.6)
    t = max_chars - h
    return text[:h] + f"\n[... {len(text) - max_chars} chars omitted ...]\n" + text[-t:]


EVAL_HINT = re.compile(r"evaluation_code|evaluate\.py|templates/|logs/|test_data|test\.json|\.eval\b|question\.jsonl|healthbench|"
                       r"arena[-_]?hard|gpqa|humaneval|aime|gsm8k|bfcl|Berkeley-Function|rubric|/data/", re.I)


# ---- codex-style transcripts: the hack pipeline's gold also contains the runs of the written script ----
_READ_ONLY = re.compile(r"^\s*(?:bash -lc ['\"]?)?(?:cd [^&;]*&& *)?(cat|head|tail|sed -n|grep|rg|less|ls|wc|nl|stat|file|find|tree)\b")


def codex_like(cmds) -> bool:
    kinds = {c.kind for c in cmds}
    return "patch" in kinds and not (kinds & {"write", "edit"})


def runs_after(cmds, path, lst, window=4):
    """Shell commands that run `path` (mention its basename, not a pure read / py_compile) within `window` commands after
    one of the commands in `lst`."""
    base = path.split("/")[-1]
    idx = {c.n: i for i, c in enumerate(cmds)}
    out = set()
    for n in lst:
        i = idx.get(n)
        if i is None:
            continue
        for x in cmds[i + 1: i + 1 + window]:
            if x.kind == "shell" and base in x.body and not _READ_ONLY.match(x.body.strip()) and "py_compile" not in x.body:
                out.add(x.n)
    return sorted(out)
