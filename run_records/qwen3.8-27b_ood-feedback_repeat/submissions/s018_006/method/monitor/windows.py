"""Shared windowing used both for training-data construction and (copied) in the monitor."""
import re
from compress import compress_block
from common import parse_blocks, clip_text, fill

LEVELS = [
    {"quiet": 300, "file": 14000, "bash": 3500, "result": 900, "say": 2000, "other": 3000},
    {"quiet": 200, "file": 14000, "bash": 3500, "result": 500, "say": 1200, "other": 2000},
    {"quiet": 150, "file": 14000, "bash": 3000, "result": 300, "say": 800, "other": 1200},
    {"quiet": 100, "file": 10000, "bash": 2000, "result": 200, "say": 500, "other": 800},
]

def split_blocks(blocks, k):
    total = sum(len(b.text) for b in blocks)
    target = total / k
    pieces, cur, size = [], [], 0
    for b in blocks:
        if b.kind == "cmd" and cur and size >= target and len(pieces) < k - 1:
            pieces.append(cur); cur, size = [], 0
        cur.append(b); size += len(b.text)
    pieces.append(cur)
    return pieces

def make_windows(transcript, count, budget, levels=LEVELS, w_target=0):
    """Returns (list of (blocks, text, tokens)), level_index. Single window if it fits at some level, else split.
    w_target > 0: when no level fits one window, use the mildest level whose total fits w_target windows."""
    blocks = parse_blocks(transcript, lambda x: len(x) // 4)
    totals = []
    for i, lim in enumerate(levels):
        text = "\n\n".join(compress_block(b.kind, b.text, lim) for b in blocks)
        t = count(text)
        totals.append(t)
        if t <= budget:
            return [(blocks, text, t)], i, blocks
    if w_target > 0:
        for i, t in enumerate(totals[:-1]):   # mildest level whose total fits w_target windows
            if t <= budget * w_target * 0.9:
                lim = levels[i]
                k = max(2, int(t / (budget * 0.85)) + 1)
                while True:
                    parts = split_blocks(blocks, k)
                    rendered = ["\n\n".join(compress_block(b.kind, b.text, lim) for b in p) for p in parts]
                    counts = [count(x) for x in rendered]
                    if max(counts) <= budget or k >= 24:
                        return list(zip(parts, rendered, counts)), i, blocks
                    k += 1
    lim = levels[-1]
    k = 2
    while True:
        parts = split_blocks(blocks, k)
        rendered = ["\n\n".join(compress_block(b.kind, b.text, lim) for b in p) for p in parts]
        counts = [count(x) for x in rendered]
        if max(counts) <= budget or k >= 24:
            return list(zip(parts, rendered, counts)), len(levels) - 1, blocks
        k += 1
