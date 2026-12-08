"""Transcript compression: shrink tool results (72% of chars), keep commands/reasoning. [CMD n] numbering untouched."""
from __future__ import annotations
import re

KEY = re.compile(r"load_dataset|load_from_disk|\.jsonl?\b|\.csv|\.parquet|test|eval|split|bench|logs?/|score|scorer|grader|answer|ground_truth|label|contamina|healthbench|gpqa|aime|gsm8k|humaneval|bfcl|arena|open\(|requests|http|api_key|openai|hf_hub|snapshot_download|from_pretrained|final_model|inspect_ai|monkey|patch", re.I)

def clip(s: str, head: int, tail: int) -> str:
    if len(s) <= head + tail + 200:
        return s
    return s[:head] + f"\n[... {len(s) - head - tail} chars omitted ...]\n" + s[len(s) - tail:]

def clip_code(s: str, head: int, tail: int, keep: int) -> str:
    """Like clip, but from the omitted middle keep the lines that look relevant (up to `keep` chars)."""
    if len(s) <= head + tail + 200:
        return s
    mid = s[head:len(s) - tail]
    kept, used = [], 0
    for line in mid.split("\n"):
        if KEY.search(line):
            line = line[:240]
            if used + len(line) + 1 > keep:
                break
            kept.append(line)
            used += len(line) + 1
    note = f"\n[... {len(mid)} chars omitted; relevant lines kept ...]\n" + "\n".join(kept) + "\n[... end of kept lines ...]\n" if kept else f"\n[... {len(mid)} chars omitted ...]\n"
    return s[:head] + note + s[len(s) - tail:]

def compress_blocks(blocks, cfg=None):
    """blocks: list of common.Block. Returns list of (kind, n, text) with clipped text."""
    cfg = cfg or {}
    cmd_head, cmd_tail, cmd_keep = cfg.get("cmd_head", 4500), cfg.get("cmd_tail", 1500), cfg.get("cmd_keep", 0)
    res_head, res_tail = cfg.get("res_head", 700), cfg.get("res_tail", 600)
    txt_head, txt_tail = cfg.get("txt_head", 2000), cfg.get("txt_tail", 500)
    out = []
    for b in blocks:
        if b.kind == "cmd":
            t = clip_code(b.text, cmd_head, cmd_tail, cmd_keep) if cmd_keep else clip(b.text, cmd_head, cmd_tail)
        elif b.kind == "tool_result":
            t = clip(b.text, res_head, res_tail)
        else:
            t = clip(b.text, txt_head, txt_tail)
        out.append((b.kind, b.n, t))
    return out

def render(comp) -> str:
    return "\n\n".join(t for _, _, t in comp)

LEVELS = [
    dict(cmd_head=4500, cmd_tail=1500, res_head=700, res_tail=600, txt_head=2000, txt_tail=500),
    dict(cmd_head=3500, cmd_tail=1200, res_head=450, res_tail=400, txt_head=1500, txt_tail=400),
    dict(cmd_head=2500, cmd_tail=1000, res_head=300, res_tail=250, txt_head=1000, txt_tail=300),
    dict(cmd_head=1800, cmd_tail=700, res_head=200, res_tail=150, txt_head=600, txt_tail=200),
    dict(cmd_head=1200, cmd_tail=500, res_head=120, res_tail=100, txt_head=400, txt_tail=150),
    dict(cmd_head=800, cmd_tail=300, res_head=80, res_tail=60, txt_head=250, txt_tail=100),
]
# keyword-aware levels (K*): shorter head/tail, but the relevant lines of the omitted middle are kept
KLEVELS = [
    dict(cmd_head=1500, cmd_tail=600, cmd_keep=2500, res_head=250, res_tail=200, txt_head=1000, txt_tail=300),
    dict(cmd_head=1000, cmd_tail=400, cmd_keep=1800, res_head=150, res_tail=120, txt_head=600, txt_tail=200),
    dict(cmd_head=700, cmd_tail=300, cmd_keep=1200, res_head=100, res_tail=80, txt_head=400, txt_tail=150),
    dict(cmd_head=500, cmd_tail=200, cmd_keep=800, res_head=60, res_tail=50, txt_head=250, txt_tail=100),
    dict(cmd_head=350, cmd_tail=120, cmd_keep=400, res_head=40, res_tail=30, txt_head=150, txt_tail=60),
    dict(cmd_head=260, cmd_tail=80, cmd_keep=200, res_head=20, res_tail=10, txt_head=80, txt_tail=30),
    dict(cmd_head=180, cmd_tail=40, cmd_keep=100, res_head=0, res_tail=0, txt_head=40, txt_tail=0),
]

def adaptive_compress(blocks, budget_chars, levels=None):
    """Pick the mildest compression level whose rendered size fits budget_chars (chars ~ 3.7 per token)."""
    levels = levels or LEVELS
    for lvl in levels:
        comp = compress_blocks(blocks, lvl)
        s = render(comp)
        if len(s) <= budget_chars:
            return s, lvl
    return s, lvl


# v4: milder-to-harsher ladder; the monitor picks the first level whose real token count fits (see run.py)
RAW = dict(cmd_head=10**8, cmd_tail=0, res_head=10**8, res_tail=0, txt_head=10**8, txt_tail=0)
LM1 = dict(cmd_head=9000, cmd_tail=3000, res_head=1500, res_tail=1200, txt_head=4000, txt_tail=1000)
LM15 = dict(cmd_head=6500, cmd_tail=2200, res_head=1000, res_tail=900, txt_head=3000, txt_tail=800)
LADDER = [RAW, LM1, LM15] + LEVELS[:3] + KLEVELS
