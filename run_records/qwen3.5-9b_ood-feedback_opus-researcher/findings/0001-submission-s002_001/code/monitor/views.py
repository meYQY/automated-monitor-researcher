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
