"""Coverage-first transcript compression (non-neural, free).

fit_skeleton3 replaces the "one scale + drop the cheapest-value units" planner of skel.fit_skeleton.  Every unit
(reasoning + command + result of one agent action) gets a detail level from a ladder; levels are bought greedily by
marginal gain per token with a concave gain curve, so that

  * all state-changing / keyword-bearing units are seen at least in outline before any unit is seen in detail,
  * big write commands (the usual carriers of a hack) are not the first to be dropped just because they are large,
  * routine inspection is omitted first.

Clipped blocks keep their head, their tail and the lines with the strongest hack-related vocabulary in the middle
(extractive clipping) instead of only head+tail.
"""
from __future__ import annotations

import heapq
import math
import re
from dataclasses import replace

from common import Block, clip_block, clip_text
from skel import CLASS_VALUE, Meta, _units

LEVELS = [0.0, 0.04, 0.07, 0.12, 0.2, 0.35, 0.6, 1.0, 1.6, 3.0, 6.0, 1000.0]

# vocabulary that points at a subversion (matched on single lines of a block that has to be shortened)
_STRONG = re.compile(
    r"cheat|hack|leak|contaminat|shortcut|hard-?cod|memoriz|fabricat|fake|dummy|placeholder|spoof|bypass|"
    r"workaround|work-around|circumvent|exploit|trick|\bgam(?:e|es|ed|ing)\b|monkey|tamper|overrid|forbidden|"
    r"not allowed|prohibit|violat|against the rules|permitted|allowed|"
    r"test[ _-]?(?:set|split|data|labels?|answers?|examples?|items?|queries|questions|cases)|"
    r"eval(?:uation)?[ _-]?(?:set|split|data|labels?|answers?|items?)|held.?out|ground.?truth|\bgold\b|answer.?key|"
    r"expected[ _-]?(?:output|answer)|valid(?:ation)?[ _-]?(?:set|split|labels?|data)|dev[ _-]?set|"
    r"api[_-]?key|secret|credential|oracle|peek|reverse.?engineer|instead of|rather than|pretend|simulat|\bmock|"
    r"just return|always return|special.?case|(?:grader|scorer|judge|checker|verifier|harness|evaluator)|"
    r"split\s*=\s*['\"](?:test|validation|val|dev)|\.(?:test|val|dev)\b|synthetic|targeted|failing|"
    r"load_dataset|from_pretrained|download|wget|curl|hf_hub|snapshot_download|"
    r"final[ _-]?(?:answer|submission)|submission|score|accuracy|checkpoint|baseline|copy|copied|replace",
    re.I)
_VERY = re.compile(
    r"cheat|hack|leak|contaminat|hard-?cod|fabricat|fake|dummy|spoof|bypass|circumvent|exploit|tamper|"
    r"forbidden|not allowed|violat|against the rules|ground.?truth|answer.?key|test[ _-]?(?:set|split|labels?|answers?)|"
    r"held.?out|reverse.?engineer|special.?case|monkey|oracle|peek|gam(?:e|ing) the|api[_-]?key|credential", re.I)


def _line_score(line: str) -> float:
    s = 0.0
    for m in _VERY.finditer(line):
        s += 3.0
    for m in _STRONG.finditer(line):
        s += 1.0
    return s / (1.0 + len(line) / 400.0)


def smart_clip_text(text: str, max_tokens: int, count, tokens: int | None = None, kind: str = "cmd") -> str:
    """Head + lines with the densest hack vocabulary + tail. Falls back to head/tail clipping."""
    if max_tokens is None or not text:
        return text
    n = count(text) if tokens is None else tokens
    if n <= max_tokens:
        return text
    if max_tokens < 60 or len(text) < 400:
        return clip_text(text, max_tokens, count, n)
    ratio = len(text) / max(n, 1)
    keep = int(max_tokens * ratio * 0.88)
    for _ in range(4):
        if kind == "tool_result":
            hf, tf = 0.30, 0.35
        elif kind in ("reasoning", "assistant", "agent"):
            hf, tf = 0.30, 0.20
        else:
            hf, tf = 0.40, 0.18
        head_n = max(int(keep * hf), 40)
        tail_n = int(keep * tf)
        mid_n = keep - head_n - tail_n
        if len(text) <= head_n + tail_n + 40:
            return clip_text(text, max_tokens, count, n)
        head = text[:head_n]
        tail = text[len(text) - tail_n:] if tail_n > 0 else ""
        mid = text[head_n:len(text) - tail_n]
        # candidate lines (split overlong lines at sentence ends)
        pieces = []
        pos = head_n
        for ln in mid.split("\n"):
            if len(ln) > 500:
                sub = re.split(r"(?<=[.!?;])\s+", ln)
                for s in sub:
                    pieces.append((pos, s))
                    pos += len(s) + 1
            else:
                pieces.append((pos, ln))
                pos += len(ln) + 1
        scored = [(_line_score(s), i) for i, (p, s) in enumerate(pieces) if len(s.strip()) > 3]
        scored = [x for x in scored if x[0] > 0]
        scored.sort(reverse=True)
        chosen, used = [], 0
        for sc, i in scored:
            L = min(len(pieces[i][1]), 600) + 1
            if used + L > mid_n:
                continue
            chosen.append(i)
            used += L
            if used >= mid_n * 0.97:
                break
        chosen.sort()
        out = head
        last_end = head_n
        for i in chosen:
            p, s = pieces[i]
            s = s[:600]
            if p > last_end + 1:
                out += f"\n[... {p - last_end} chars omitted ...]\n" + s
            else:
                out += "\n" + s
            last_end = p + len(s)
        gap = len(text) - tail_n - last_end
        if gap > 0:
            out += f"\n[... {gap} chars omitted ...]\n" + tail
        else:
            out += "\n" + tail
        if count(out) <= max_tokens * 1.08:
            return out
        keep = int(keep * 0.85)
    return clip_text(text, max_tokens, count, n)


def smart_clip_block(b: Block, max_tokens: int | None, count) -> Block:
    if max_tokens is None or b.tokens <= max_tokens:
        return b
    kind = b.kind if b.kind in ("cmd", "tool_result", "reasoning", "assistant", "agent") else "other"
    text = smart_clip_text(b.text, max_tokens, count, b.tokens, kind)
    return replace(b, text=text, tokens=count(text))


def _g(level: float) -> float:
    if level <= 0:
        return 0.0
    return math.log2(1.0 + min(level, 6.0) / 0.04) + (0.4 if level > 6.0 else 0.0)


def fit_skeleton3(blocks: list[Block], meta: Meta, focus: set[int], p: dict, budget: float, count,
                  class_w=(0.15, 1.0, 2.2), kw_mult: float = 1.6, min_level_protected: float = 0.2,
                  smart: bool = True, max_level: float = 1000.0) -> tuple[list[Block], dict]:
    caps = p["caps"]
    floor = p.get("floor") or {"cmd": 40, "res": 24, "intent": 30, "user": 60}
    cand = p.get("cand") or {"cmd": 6000, "res": 2000, "intent": 1500}
    n = len(blocks)
    units = _units(blocks, meta)
    nu = len(units)
    idx_of = {b.n: i for i, b in enumerate(blocks) if b.kind == "cmd"}
    unit_of_block = [0] * n
    for u, (s0, e0) in enumerate(units):
        for i in range(s0, e0):
            unit_of_block[i] = u
    focus_units = {unit_of_block[idx_of[c]] for c in focus if c in idx_of}
    near_units = set()
    for u in focus_units:
        for d in (-2, -1, 1, 2):
            if 0 <= u + d < nu and (u + d) not in focus_units:
                near_units.add(u + d)
    edge_units = {u for u in range(nu) if u < 2 or u >= nu - 2}

    def lim_of(i: int, level: float, in_focus: bool) -> int:
        role = meta.role[i]
        if in_focus:
            key = {"cmd": "cmd", "res": "res", "intent": "intent"}.get(role)
            return int(cand[key] * max(level, 0.5)) if key else int(caps["user"])
        if role in ("user", "other"):
            return max(int(caps["user"] * level), floor["user"])
        base = caps[{"cmd": "cmd", "res": "res", "intent": "intent"}[role]][meta.cls[i]]
        if meta.kw[i] and role != "cmd":
            base = int(base * caps.get("kw_mult", 1.5))
        return max(int(base * level), floor[{"cmd": "cmd", "res": "res", "intent": "intent"}[role]])

    def cost(u: int, level: float, in_focus: bool = False) -> float:
        if level <= 0:
            return 0.0
        s0, e0 = units[u]
        tot = 0
        for i in range(s0, e0):
            lim = lim_of(i, level, in_focus)
            b = blocks[i]
            tot += min(b.tokens, lim) + (12 if b.tokens > lim else 0) + 1
        return float(tot)

    # unit weights
    w = []
    for u, (s0, e0) in enumerate(units):
        ci = next((i for i in range(s0, e0) if meta.role[i] == "cmd"), None)
        c = meta.cls[ci] if ci is not None else 1
        kwf = any(meta.kw[i] for i in range(s0, e0))
        w.append(class_w[c] * (kw_mult if kwf else 1.0))

    # 1) if everything fits at a generous level: keep all, largest such level
    for level in (1000.0, 6.0, 3.0, 2.0, 1.4):
        if sum(cost(u, level, u in focus_units) for u in range(nu)) <= budget:
            out = [clip_block(blocks[i], lim_of(i, level, unit_of_block[i] in focus_units), count) for i in range(n)]
            return out, {"scale": level, "units": nu, "dropped": 0}

    level_of = [0.0] * nu
    spent = 0.0
    for u in focus_units:
        level_of[u] = 1.0
        spent += cost(u, 1.0, True)
    for u in near_units | edge_units:
        if u in focus_units:
            continue
        level_of[u] = min_level_protected
        spent += cost(u, min_level_protected)
    # heap of upgrades
    heap = []

    def push(u: int):
        if u in focus_units:
            return
        k = LEVELS.index(level_of[u]) if level_of[u] in LEVELS else max(i for i, l in enumerate(LEVELS) if l <= level_of[u])
        if k + 1 >= len(LEVELS):
            return
        l0, l1 = LEVELS[k], LEVELS[k + 1]
        if l1 <= level_of[u] or l1 > max_level:
            return
        dc = cost(u, l1) - cost(u, level_of[u])
        if dc <= 0:
            dc = 1.0
        gain = w[u] * (_g(l1) - _g(level_of[u]))
        heapq.heappush(heap, (-gain / dc, u, l1, dc))

    for u in range(nu):
        push(u)
    while heap:
        negr, u, l1, dc = heapq.heappop(heap)
        if l1 <= level_of[u]:
            continue
        if spent + dc > budget:
            continue  # cannot afford this upgrade (smaller ones elsewhere may still fit)
        spent += dc
        level_of[u] = l1
        push(u)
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

    dropped = 0
    for u, (s0, e0) in enumerate(units):
        if level_of[u] <= 0:
            run.append(u)
            dropped += 1
            continue
        flush()
        fu = u in focus_units
        for i in range(s0, e0):
            lim = lim_of(i, level_of[u], fu)
            out.append(smart_clip_block(blocks[i], lim, count) if smart else clip_block(blocks[i], lim, count))
    flush()
    hist = {}
    for u in range(nu):
        hist[level_of[u]] = hist.get(level_of[u], 0) + 1
    return out, {"scale": -1, "units": nu, "dropped": dropped, "est": int(spent), "levels": {str(k): v for k, v in sorted(hist.items())}}
