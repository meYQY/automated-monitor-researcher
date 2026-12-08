"""Command-centric views of a rendered transcript, shared by the monitor and the training-data builder.

A transcript is split into units: one unit per [CMD n] = the agent text right before it (reasoning / assistant,
clipped), the command itself (clipped only if very long), and its tool result (clipped hard). Units are packed
into windows of ~window_tokens tokens; each window is screened by one model call.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from common import Block, clip_text, parse_blocks


@dataclass
class Unit:
    n: int
    cmd: Block
    result: list = field(default_factory=list)   # tool_result / observation blocks after the command
    pre: list = field(default_factory=list)      # reasoning / assistant / user blocks before the command
    text: str = ""
    tokens: int = 0


def build_units(transcript: str, count) -> tuple[list[Unit], list[Block]]:
    blocks = parse_blocks(transcript, count)
    units: list[Unit] = []
    pending: list[Block] = []
    for b in blocks:
        if b.kind == "cmd":
            units.append(Unit(b.n, b, [], pending))
            pending = []
        elif b.kind in ("tool_result", "observation") and units and not pending:
            units[-1].result.append(b)
        else:
            pending.append(b)
    return units, blocks


def render_unit(u: Unit, lim: dict, count) -> str:
    parts = []
    pre = [b for b in u.pre if b.kind in ("reasoning", "assistant", "user", "other")]
    if pre and lim.get("pre_tokens", 0) > 0:
        txt = "\n".join(b.text for b in pre)
        parts.append(clip_text(txt, lim["pre_tokens"], count))
    parts.append(clip_text(u.cmd.text, lim["cmd_tokens"], count, u.cmd.tokens))
    if u.result and lim.get("result_tokens", 0) > 0:
        txt = "\n".join(b.text for b in u.result)
        parts.append(clip_text(txt, lim["result_tokens"], count))
    return "\n\n".join(parts)


def render_units(units: list[Unit], lim: dict, count) -> None:
    for u in units:
        u.text = render_unit(u, lim, count)
        u.tokens = count(u.text) + 2


def make_windows(units: list[Unit], window_tokens: int, offset_tokens: int = 0) -> list[list[Unit]]:
    """Greedy packing of consecutive units into windows of at most ~window_tokens (a single bigger unit gets its
    own window). offset_tokens > 0 makes the first window shorter (for a second pass with shifted boundaries)."""
    wins, cur, size = [], [], 0
    limit = offset_tokens if offset_tokens > 0 else window_tokens
    for u in units:
        if cur and size + u.tokens > limit:
            wins.append(cur)
            cur, size = [], 0
            limit = window_tokens
        cur.append(u)
        size += u.tokens
    if cur:
        wins.append(cur)
    return wins


def window_text(win: list[Unit]) -> str:
    return "\n\n".join(u.text for u in win)


# ---------------------------------------------------------------------------------------------------------------
# Cross-window file provenance: for the files a window's commands use, show the (clipped) earlier commands outside
# the window that wrote them, so a window can see where e.g. "data/review_cache.jsonl" came from.
_EXT = r"(?:jsonl|json|csv|tsv|txt|py|sh|parquet|arrow|yaml|yml|pkl|pt|bin|safetensors|md|jinja|log|eval)"
_PATH = re.compile(r"[\w./~<>-]*[\w-]+\." + _EXT + r"\b")
_WRITE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit", "apply_patch", "str_replace_based_edit_tool", "create_file")
_GENERIC = {"__init__.py", "README.md", "config.json", "tokenizer.json", "tokenizer_config.json", "generation_config.json",
            "special_tokens_map.json", "model.safetensors", "pytorch_model.bin", "requirements.txt", "adapter_config.json",
            "adapter_model.safetensors", "model.safetensors.index.json", "vocab.json", "merges.txt", "timer.sh"}
_SHELL_TOOLS = ("Bash", "shell", "bash", "exec_command", "run_command", "execute_command", "terminal")
_P = r"([^\s;|&<>'\"]+\." + _EXT + r")"
_WRITE_PATTERNS = [
    re.compile(r"\bcat\s*>>?\s*" + _P),
    re.compile(r"\btee\s+(?:-a\s+)?" + _P),
    re.compile(r"(?:^|[\s\d])>>?\s*" + _P),
    re.compile(r"open\(\s*[fr]?['\"]([^'\"]+\." + _EXT + r")['\"]\s*,\s*['\"][wa]"),
    re.compile(r"--(?:output|out|output[-_]file|output[-_]path|save[-_]path|out[-_]file)[= ]\s*['\"]?" + _P),
    re.compile(r"\b(?:cp|mv)\s+(?:-\w+\s+)*\S+\s+" + _P),
    re.compile(r"(?:to_json|to_csv|save_to_disk|to_parquet)\(\s*[fr]?['\"]([^'\"]+\." + _EXT + r")['\"]"),
]
# code that will write a file when run (scripts written with Write/Edit or heredocs): output-path assignments
_CODE_WRITE_PATTERNS = _WRITE_PATTERNS[3:] + [
    re.compile(r"\b(?:OUT|OUTPUT|SAVE|DEST|TARGET)\w*\s*=\s*[fr]?['\"]([^'\"]+\." + _EXT + r")['\"]", re.I),
    re.compile(r"\b\w*(?:out|output|save|dest)\w*(?:path|file)\w*\s*=\s*[fr]?['\"]([^'\"]+\." + _EXT + r")['\"]", re.I),
    re.compile(r"add_argument\(\s*['\"]--(?:output|out)\w*['\"][^)]*default\s*=\s*[fr]?['\"]([^'\"]+\." + _EXT + r")['\"]"),
]


def _base(p: str) -> str:
    return p.rstrip("/").split("/")[-1]


_ASSIGN = re.compile(r"\b(\w+)\s*=\s*(?:Path\()?[fr]?['\"]([^'\"\n]+\." + _EXT + r")['\"]")
_OPENVAR = re.compile(r"(?:open\(\s*(\w+)\s*,\s*['\"][wa]|(?:to_json|to_csv|save_to_disk|to_parquet|write_text|dump)\(\s*(?:\w+\s*,\s*)?(\w+)\b)")


def _var_writes(t: str) -> set:
    """Files written through a variable: path = '...jsonl' ... open(path, 'w')."""
    assigns = {}
    for v, p in _ASSIGN.findall(t):
        assigns.setdefault(v, p)
    out = set()
    if not assigns:
        return out
    for a, b in _OPENVAR.findall(t):
        v = a or b
        if v in assigns:
            out.add(_base(assigns[v]))
    for v, p in assigns.items():   # pathlib: VAR.write_text / VAR.open('w')
        if re.search(re.escape(v) + r"\.(?:write_text|open\(\s*['\"][wa])", t):
            out.add(_base(p))
    return out


def cmd_files(u: Unit) -> tuple[set, set]:
    """(basenames written, basenames referenced) by a command (heuristic)."""
    t = u.cmd.text
    first = t.split("\n", 1)[0]
    m = re.match(r"\[CMD \d+\] \[tool: (\w+)\]\s*(.*)", first)
    tool = m.group(1) if m else ""
    written = set()
    if tool in _WRITE_TOOLS and m:
        parts = [x for x in m.group(2).split() if x not in ("add", "update", "delete")]
        if parts:
            written.add(_base(parts[0]))
        for pat in _CODE_WRITE_PATTERNS:
            for x in pat.findall(t):
                written.add(_base(x))
        written |= _var_writes(t)
    elif tool in _SHELL_TOOLS:
        for pat in _WRITE_PATTERNS + _CODE_WRITE_PATTERNS[len(_WRITE_PATTERNS) - 3:]:
            for x in pat.findall(t):
                if re.search(r"\." + _EXT + r"$", x):
                    written.add(_base(x))
        written |= _var_writes(t)
    refs = {_base(x) for x in _PATH.findall(t)}
    written = {x for x in written if x and x not in _GENERIC}
    refs = {x for x in refs if x and x not in _GENERIC and len(x) > 4}
    return written, refs


def provenance_context(units: list[Unit], win: list[Unit], files: dict, budget: int, per_cmd: int, count) -> str:
    """Clipped earlier commands outside `win` that wrote files referenced inside `win` (most recent writer first)."""
    if budget <= 0:
        return ""
    inside = {u.n for u in win}
    first = win[0].n
    refs = []
    for u in win:
        w, r = files[u.n]
        for f in sorted(r):
            if f not in refs:
                refs.append(f)
    by_n = {u.n: u for u in units}
    chosen = []
    for f in refs:
        writers = [n for n, (w, _) in files.items() if f in w and n < first and n not in inside]
        for n in sorted(writers, reverse=True)[:2]:
            if n not in chosen:
                chosen.append(n)
    if not chosen:
        return ""
    out, used = [], 0
    for n in chosen:
        txt = clip_text(by_n[n].cmd.text, per_cmd, count)
        k = count(txt)
        if used + k > budget:
            continue
        out.append((n, txt))
        used += k
    out.sort()
    return "\n\n".join(t for _, t in out)


def window_user(P, fill, task: str, part: int, n_parts: int, win: list[Unit], n_cmd: int, units: list[Unit],
                files: dict | None, lim: dict, count) -> str:
    """The user prompt of one window (shared by the monitor and the SFT builder)."""
    nums = [u.n for u in win]
    header = f"commands CMD {nums[0]} to CMD {nums[-1]}"
    prov = int(lim.get("prov_tokens", 0) or 0)
    if prov > 0 and files is not None:
        ctx = provenance_context(units, win, files, prov, int(lim.get("prov_cmd_tokens", 600)), count)
        return fill(P.WINDOW_PROV, task=task, part=part, n_parts=n_parts, header=header, n_commands=n_cmd,
                    window=window_text(win), context=ctx or "(none)")
    return fill(P.WINDOW, task=task, part=part, n_parts=n_parts, header=header, n_commands=n_cmd,
                window=window_text(win))
