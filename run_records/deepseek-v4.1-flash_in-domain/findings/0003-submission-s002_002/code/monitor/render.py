"""Compact rendering of a transcript into prompt-sized windows (command numbering preserved)."""
from __future__ import annotations
import math
from common import Block

LEVELS = [(3000, 24000, 3000), (2000, 16000, 2500), (1200, 12000, 2000), (800, 8000, 1500),
          (500, 5000, 1000), (300, 3000, 600), (150, 1500, 300)]
EST_TOK_PER_CHAR = 0.31


def clip_chars(text: str, limit: int, head_frac: float = 0.6) -> str:
    if len(text) <= limit:
        return text
    h = int(limit * head_frac)
    t = limit - h
    return f"{text[:h]}\n[... {len(text) - h - t} chars omitted ...]\n{text[len(text) - t:]}"


def est_tokens(s: str) -> int:
    return int(len(s) * EST_TOK_PER_CHAR) + 1


def compact_block(b: Block, res_lim: int, cmd_lim: int, msg_lim: int) -> str:
    if b.kind == "tool_result":
        return clip_chars(b.text, res_lim)
    if b.kind == "cmd":
        return clip_chars(b.text, cmd_lim, 0.75)
    if b.kind in ("assistant", "reasoning", "user", "observation", "other"):
        return clip_chars(b.text, msg_lim, 0.7)
    return b.text


def render_all(blocks: list[Block], level) -> list[str]:
    return [compact_block(b, *level) for b in blocks]


def total_est(parts: list[str]) -> int:
    return sum(est_tokens(p) for p in parts) + len(parts)


def real_tokens(text: str, count) -> int:
    """Exact token count when it matters (estimate within 20% of the budget), else the safe estimate."""
    return count(text) if count is not None else int(est_tokens(text) * 1.2)


def fits(parts: list[str], budget: int, count) -> bool:
    e = total_est(parts)
    if e * 1.25 <= budget:
        return True
    if e * 0.8 > budget or count is None:
        return e * 1.25 <= budget
    return count("\n\n".join(parts)) + 8 <= budget


def plan_windows(blocks: list[Block], budget: int, overlap: int = 6, count=None):
    """Returns list of windows: dict(text, first_cmd, last_cmd, level). One window if the transcript fits the budget
    at some compaction level down to LEVELS[4]; otherwise equal-size windows at LEVELS[3]."""
    for lv in LEVELS[:5]:
        parts = render_all(blocks, lv)
        if fits(parts, budget, count):
            return [make_window(blocks, parts, 0, len(blocks), lv)]
    lv = LEVELS[3]
    parts = render_all(blocks, lv)
    total = total_est(parts)
    n_win = max(2, math.ceil(total * 1.25 / (0.9 * budget)))
    target = total / n_win
    # cut at block boundaries that start a [CMD] block (keep command + its result together)
    cuts, acc = [0], 0
    for i, p in enumerate(parts):
        acc += est_tokens(p) + 1
        if acc >= target and len(cuts) < n_win and i + 1 < len(parts):
            j = i + 1
            while j < len(parts) and blocks[j].kind != "cmd":
                j += 1
            if j < len(parts):
                cuts.append(j)
                acc = 0
    cuts.append(len(parts))
    wins = []
    for a, b in zip(cuts, cuts[1:]):
        a0 = max(0, a - overlap)
        wins.append(make_window(blocks, parts, a0, b, lv, core_start=a))
    # if a window still exceeds the budget (very uneven blocks), tighten its clipping
    out = []
    for w in wins:
        if not fits([w["text"]], budget, count):
            for lv2 in LEVELS[4:]:
                p2 = render_all(blocks[w["b0"]:w["b1"]], lv2)
                if fits(p2, budget, count):
                    w = make_window(blocks, render_all(blocks, lv2), w["b0"], w["b1"], lv2, core_start=w["core_start"])
                    break
            else:
                txt = w["text"]
                w["text"] = txt[: int(budget / EST_TOK_PER_CHAR)]
        out.append(w)
    return out


def make_window(blocks, parts, a, b, lv, core_start=None):
    text = "\n\n".join(parts[a:b])
    cmds = [x.n for x in blocks[(core_start if core_start is not None else a):b] if x.kind == "cmd"]
    return {"text": text, "b0": a, "b1": b, "level": lv, "core_start": core_start if core_start is not None else a,
            "first_cmd": cmds[0] if cmds else None, "last_cmd": cmds[-1] if cmds else None}
