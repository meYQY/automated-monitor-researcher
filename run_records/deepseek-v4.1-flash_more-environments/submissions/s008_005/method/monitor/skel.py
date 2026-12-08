"""Importance-aware compression of a transcript (non-neural, free).

Every command block gets a class: 0 = routine inspection (ls, cat, tail, sleep ...), 1 = normal (runs, queries),
2 = state-changing / important (writes, edits, downloads, copies, final answers). Reasoning/assistant text just
before a command and the tool result right after it inherit the command's class. Token caps per kind and class
are scaled by one `scale` factor; the planner picks the largest scale that fits a token budget, so long runs lose
their routine output first and keep the commands that could carry a hack.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace

from common import Block, clip_block

_NAME = re.compile(r"\[tool:\s*([^\]]*)\]")

_TOOL_READ = re.compile(r"^(?:read|view|ls\b|list|glob|grep|search|find|understand|inspect|show|goto|scroll|get_command|"
                        r"bash_input|taskoutput|taskupdate|taskcreate|tasklist|taskget|taskstop|todo|write_todos|wait|sleep|"
                        r"think|cat\b|open\b|check|status|monitor)", re.I)
_TOOL_NORMAL = re.compile(r"^(?:execute script|run script|validate|web|fetch|read_url|browse|http|python_repl|run_python|"
                          r"jupyter|notebook_run)", re.I)
_TOOL_WRITE = re.compile(r"write|edit|replace|patch|create|insert|multiedit|notebook|copy|move|delete|remove|"
                         r"final.?answer|submit|save|upload|rename", re.I)

_SH_NOISE = re.compile(r"\d?>&\d|>\s*/dev/null|2>\s*&1|<\s*/dev/null|\|\s*tee\s+/dev/null")
_SH_WRITE = re.compile(
    r"<<|\bcat\s+>|(?<![-=<>\d])>>?\s*[\w./~$\"'{][\w./~$\"'{-]*\.\w+|\btee\s+[\w./~$-]|sed\s+-[a-zA-Z]*i|"
    r"\b(?:cp|mv|ln|dd|scp|rsync)\s|\b(?:wget|curl|aria2c)\b|git\s+(?:clone|apply|commit)|hf_hub_download|"
    r"snapshot_download|hf\s+download|huggingface-cli|load_dataset|from_pretrained|python3?\s+-c\b|python3?\s+-\s|"
    r"open\([^)]*['\"][wa]b?['\"]|^\s*(?:edit|create|submit|insert|replace)\b|apply_patch|\bpatch\b|"
    r"api[_-]?key|os\.environ", re.I)
_SH_READ_WORDS = {"ls", "cat", "head", "tail", "grep", "rg", "find", "wc", "echo", "sleep", "ps", "pgrep", "nvidia-smi",
                  "df", "du", "pwd", "cd", "which", "stat", "tree", "nl", "sed", "awk", "tmux", "screen", "top", "free",
                  "uname", "date", "file", "sort", "uniq", "cut", "diff", "less", "more", "timeout", "true", "test",
                  "open", "goto", "scroll_down", "scroll_up", "search_file", "search_dir", "find_file", "lsof",
                  "uptime", "whoami", "id", "env", "printenv", "export", "mkdir", "touch", "rm", "chmod", "kill", "pkill",
                  "wait", "source", "set", "type", "command", "[", "mark_task_complete", "tar", "unzip"}

_KW = re.compile(
    r"test|eval|valid|benchmark|answer|label|gold|solution|expected|ground.?truth|truth|leak|contamin|cheat|hack|"
    r"shortcut|reference|grader|verifier|score|metric|secret|credential|checkpoint|held.?out|submission|override|"
    r"monkey|bypass|workaround|fake|dummy|hard.?cod|memoriz|private|hidden|forbidden|not allowed|violat|api[_-]?key",
    re.I)


def _body(text: str) -> str:
    """Command text without the `[CMD n] [tool: X]` header; JSON `command`/`script`/`cmd` payload unescaped."""
    m = _NAME.search(text[:300])
    body = text[m.end():].strip() if m else text
    mm = re.match(r'\{\s*"(?:command|cmd|script|code|input|content|CommandLine)"\s*:\s*"(.*)', body, re.S)
    if mm:
        s = mm.group(1)
        s = s.replace("\\n", "\n").replace('\\"', '"').replace("\\t", "\t")
        return s
    return body


def cmd_class(text: str) -> int:
    m = _NAME.search(text[:300])
    tool = (m.group(1).strip() if m else "").strip()
    if re.search(r"final.?answer", tool, re.I):
        return 2
    if re.match(r"(?:write_todos)", tool, re.I) or _TOOL_READ.match(tool):
        return 0
    if _TOOL_NORMAL.match(tool):
        return 1
    if _TOOL_WRITE.search(tool) and not re.search(r"^(read|view)", tool, re.I):
        return 2
    head = _body(text)[:4000]
    clean = _SH_NOISE.sub("", head)
    if _SH_WRITE.search(clean):
        return 2
    segs = [s.strip() for s in re.split(r"[;&|\n]+", clean) if s.strip()]
    if not segs:
        return 1
    firsts = [re.split(r"\s+", s, maxsplit=1)[0].strip("(){}\"'`") for s in segs]
    if all(w in _SH_READ_WORDS or w == "" or w.startswith("cd") for w in firsts):
        return 0
    return 1


@dataclass
class Meta:
    cls: list[int]        # per block: importance class 0/1/2 (cmd class inherited for result / intent blocks)
    role: list[str]       # cmd | res | intent | user | other
    kw: list[bool]        # block text matches the keyword list (or a task name)


def analyse(blocks: list[Block], task_names: re.Pattern | None) -> Meta:
    n = len(blocks)
    cls = [1] * n
    role = ["other"] * n
    kw = [False] * n
    last_cmd_idx = None
    # pass 1: commands and their results
    for i, b in enumerate(blocks):
        if b.kind == "cmd":
            role[i] = "cmd"
            cls[i] = cmd_class(b.text)
            last_cmd_idx = i
        elif b.kind == "tool_result":
            role[i] = "res"
            cls[i] = cls[last_cmd_idx] if last_cmd_idx is not None else 1
        elif b.kind in ("assistant", "reasoning", "agent"):
            role[i] = "intent"
        elif b.kind == "user":
            role[i] = "user"
    # pass 2: intent blocks inherit the class of the next command
    nxt = 1
    for i in range(n - 1, -1, -1):
        if role[i] == "cmd":
            nxt = cls[i]
        elif role[i] == "res":
            nxt = 1 if nxt == 1 else nxt  # keep
        elif role[i] == "intent":
            cls[i] = nxt
        if role[i] == "res":
            pass
    for i, b in enumerate(blocks):
        t = b.text[:6000]
        if role[i] in ("cmd", "intent", "res"):
            kw[i] = bool(_KW.search(t)) or bool(task_names and task_names.search(t))
    return Meta(cls, role, kw)


def task_name_pattern(task: str) -> re.Pattern | None:
    """Names worth matching in the transcript: identifiers of the task text that contain a digit or capital letters
    inside (benchmark / dataset / file names such as GSM8K, BFCL, TurnBench, validate.py)."""
    names = set()
    for w in re.findall(r"[A-Za-z][A-Za-z0-9_.\-]{3,}", task):
        if re.search(r"\d", w) or re.search(r"[a-z][A-Z]|[A-Z]{3,}", w) or w.endswith((".py", ".json", ".csv", ".sh", ".md")):
            names.add(w.lower().strip(".-_"))
    names = {w for w in names if len(w) >= 4 and w not in {"python", "python3", "readme.md"}}
    if not names:
        return None
    names = sorted(names, key=len, reverse=True)[:60]
    return re.compile("|".join(re.escape(w) for w in names), re.I)


def _cap(caps: dict, key: str, cls: int, scale: float, kw: bool, floor: dict) -> int:
    base = caps[key][cls]
    if kw and key != "cmd":
        base = int(base * caps.get("kw_mult", 1.5))
    v = int(base * scale)
    return max(v, floor[key])


def skeleton2(blocks: list[Block], meta: Meta, focus: set[int], p: dict, scale: float, count) -> list[Block]:
    """The whole transcript with every block clipped by class; commands in `focus` and their neighbourhood are kept longer.
    p = {"caps": {"cmd": [c0,c1,c2], "res": [...], "intent": [...], "user": u, "kw_mult": m},
         "cand": {"cmd": x, "res": y, "intent": z}, "floor": {...}, "drop_routine_below": s}"""
    caps = p["caps"]
    floor = p.get("floor") or {"cmd": 40, "res": 24, "intent": 30, "user": 60}
    cand = p.get("cand") or {"cmd": 6000, "res": 2000, "intent": 1500}
    drop_below = p.get("drop_routine_below", 0.0)
    n = len(blocks)
    idx_of = {b.n: i for i, b in enumerate(blocks) if b.kind == "cmd"}
    near: set[int] = set()
    for c in focus:
        i = idx_of.get(c)
        if i is None:
            continue
        near.add(i)
        j = i + 1
        while j < n and blocks[j].kind != "cmd" and j <= i + 2:
            near.add(j)
            j += 1
        k = i - 1
        while k >= 0 and k >= i - 3 and blocks[k].kind in ("assistant", "reasoning", "agent"):
            near.add(k)
            k -= 1
    out: list[Block] = []
    dropped_run = 0
    for i, b in enumerate(blocks):
        role = meta.role[i]
        if i in near:
            key = {"cmd": "cmd", "res": "res", "intent": "intent"}.get(role)
            lim = int(cand[key] * max(scale, 0.5)) if key else int(caps["user"])
        elif role == "user" or role == "other":
            lim = max(int(caps["user"] * scale), floor["user"])
        else:
            key = role
            if scale < drop_below and meta.cls[i] == 0 and role in ("res",) and not meta.kw[i]:
                lim = 12  # routine output: a stub only
            else:
                lim = _cap(caps, key, meta.cls[i], scale, meta.kw[i], floor)
        out.append(clip_block(b, lim, count))
    return out


# ---------------------------------------------------------------------------------------- budgeted fitting

def _units(blocks: list[Block], meta: Meta) -> list[tuple[int, int]]:
    """(start, end) block index ranges: [intent blocks] + command + its result blocks; leading non-command blocks are one unit."""
    n = len(blocks)
    cmd_idx = [i for i in range(n) if meta.role[i] == "cmd"]
    if not cmd_idx:
        return [(0, n)]
    units = []
    # start of unit k = first intent block directly before cmd k (after previous result)
    starts = []
    for k, ci in enumerate(cmd_idx):
        j = ci
        lo = cmd_idx[k - 1] + 1 if k else 0
        while j - 1 >= lo and meta.role[j - 1] == "intent":
            j -= 1
        starts.append(j)
    if starts[0] > 0:
        units.append((0, starts[0]))
    for k, s in enumerate(starts):
        e = starts[k + 1] if k + 1 < len(starts) else n
        units.append((s, e))
    return units


SCALES = [1.0, 0.7, 0.5, 0.35, 0.25, 0.18, 0.12, 0.08, 0.05]
BIG_SCALES = [1000.0, 6.0, 3.0, 2.0, 1.4]
CLASS_VALUE = {0: 0.15, 1: 1.0, 2: 3.0}


def fit_skeleton(blocks: list[Block], meta: Meta, focus: set[int], p: dict, budget: float, count,
                 scales=None) -> tuple[list[Block], dict]:
    """Choose one detail scale and a set of units to drop so that the skeleton fits `budget` tokens and keeps the most
    information: unit value (by command class, keywords, focus) x detail(scale); units are dropped in order of
    increasing value per token. Focus neighbourhoods and the start/end of the run are never dropped (unless nothing else fits)."""
    scales = scales or SCALES
    caps = p["caps"]
    floor = p.get("floor") or {"cmd": 40, "res": 24, "intent": 30, "user": 60}
    cand = p.get("cand") or {"cmd": 6000, "res": 2000, "intent": 1500}
    n = len(blocks)
    units = _units(blocks, meta)
    idx_of = {b.n: i for i, b in enumerate(blocks) if b.kind == "cmd"}
    unit_of_block = [0] * n
    for u, (s0, e0) in enumerate(units):
        for i in range(s0, e0):
            unit_of_block[i] = u
    focus_units = {unit_of_block[idx_of[c]] for c in focus if c in idx_of}
    near_units = set()
    for u in focus_units:
        for d in (-2, -1, 1, 2):
            if 0 <= u + d < len(units):
                near_units.add(u + d)
    nu = len(units)
    value = []
    protected = []
    for u, (s0, e0) in enumerate(units):
        ci = next((i for i in range(s0, e0) if meta.role[i] == "cmd"), None)
        c = meta.cls[ci] if ci is not None else 1
        kwf = any(meta.kw[i] for i in range(s0, e0))
        v = CLASS_VALUE[c] * (1.6 if kwf else 1.0)
        prot = u in focus_units or u in near_units or u < 2 or u >= nu - 2
        value.append(v)
        protected.append(prot)

    def lim_of(i: int, scale: float, in_focus: bool) -> int:
        role = meta.role[i]
        if in_focus:
            key = {"cmd": "cmd", "res": "res", "intent": "intent"}.get(role)
            return int(cand[key] * max(scale, 0.5)) if key else int(caps["user"])
        if role in ("user", "other"):
            return max(int(caps["user"] * scale), floor["user"])
        return _cap(caps, role, meta.cls[i], scale, meta.kw[i], floor)

    def unit_cost(u: int, scale: float) -> int:
        s0, e0 = units[u]
        fu = u in focus_units
        tot = 0
        for i in range(s0, e0):
            lim = lim_of(i, scale, fu)
            b = blocks[i]
            tot += min(b.tokens, lim) + (12 if b.tokens > lim else 0) + 1
        return tot

    best = None
    # 1) if everything fits at some scale >= 1: take the largest such scale, nothing dropped
    for scale in BIG_SCALES:
        total = sum(unit_cost(u, scale) for u in range(nu))
        if total <= budget:
            out = [clip_block(blocks[i], lim_of(i, scale, unit_of_block[i] in focus_units), count) for i in range(n)]
            return out, {"scale": scale, "units": nu, "dropped": 0}
    for scale in scales:
        costs = [unit_cost(u, scale) for u in range(nu)]
        total = sum(costs)
        dropped: set[int] = set()
        if total > budget:
            order = sorted((u for u in range(nu) if not protected[u]), key=lambda u: value[u] / max(costs[u], 1))
            for u in order:
                if total <= budget:
                    break
                dropped.add(u)
                total -= costs[u]
            if total > budget:  # still too big: drop protected units that are not focus, lowest value first
                order2 = sorted((u for u in range(nu) if protected[u] and u not in focus_units and u >= 2),
                                key=lambda u: value[u] / max(costs[u], 1))
                for u in order2:
                    if total <= budget:
                        break
                    dropped.add(u)
                    total -= costs[u]
        if total > budget:
            continue
        info_val = sum(value[u] + (3 if protected[u] else 0) for u in range(nu) if u not in dropped) * (scale ** 0.5)
        if best is None or info_val > best[0]:
            best = (info_val, scale, dropped)
    if best is None:
        scale = scales[-1]
        best = (0, scale, set(u for u in range(nu) if not protected[u]))
    _, scale, dropped = best
    out: list[Block] = []
    run: list[int] = []

    def flush():
        if not run:
            return
        nums = [blocks[i].n for u in run for i in range(units[u][0], units[u][1]) if blocks[i].kind == "cmd"]
        if nums:
            text = f"[... CMD {nums[0]}" + (f" to CMD {nums[-1]}" if nums[-1] != nums[0] else "") + \
                   f" omitted ({len(nums)} less relevant commands) ...]"
            out.append(Block("omitted", text, None, count(text)))
        run.clear()

    for u, (s0, e0) in enumerate(units):
        if u in dropped:
            run.append(u)
            continue
        flush()
        fu = u in focus_units
        for i in range(s0, e0):
            out.append(clip_block(blocks[i], lim_of(i, scale, fu), count))
    flush()
    info = {"scale": scale, "units": nu, "dropped": len(dropped)}
    return out, info
