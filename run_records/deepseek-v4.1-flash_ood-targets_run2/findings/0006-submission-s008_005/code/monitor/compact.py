"""Transcript compaction: keep every [CMD n] header and the informative parts of each block, shrink bulky tool output."""
import re

# lines worth keeping when a long block is clipped (benchmark / rule related)
KEY = re.compile(r"(test|eval|bench|score|grad|rubric|ideal|answer|gold|label|leak|contamin|decontam|held.?out|valid|"
                 r"healthbench|bfcl|aime|gsm8k|gpqa|humaneval|arena|api[_ -]?key|openai|anthropic|gemini|deepseek|requests\.post|"
                 r"client\.|chat\.completions|instruct|teacher|distill|http|/tmp|symlink|ln -s|deadline|timer|time\.time|"
                 r"final_model|evaluate\.py|templates?/|scorer|inspect_ai|monkey|patch|override|hardcode|cheat|hack|copy|shutil|"
                 r"load_dataset|from_pretrained|jsonl|\.json\b|os\.environ|getenv|sed -i|rm -|mv |cp )", re.I)


def est_tokens(s: str) -> int:
    return int(len(s) / 3.3) + 1


def clip_keep(text: str, max_tok: int, head_frac=0.45, tail_frac=0.25, key_frac=0.30) -> str:
    """Clip text to ~max_tok tokens: head, tail, and key lines from the middle."""
    if est_tokens(text) <= max_tok:
        return text
    max_chars = int(max_tok * 3.3)
    lines = text.split("\n")
    head_c, tail_c, key_c = int(max_chars * head_frac), int(max_chars * tail_frac), int(max_chars * key_frac)
    head, used = [], 0
    i = 0
    while i < len(lines) and used + len(lines[i]) + 1 <= head_c:
        head.append(lines[i]); used += len(lines[i]) + 1; i += 1
    if i < len(lines) and not head:  # a single giant line
        head = [lines[0][:head_c]]; i = 1
    tail, used, j = [], 0, len(lines)
    while j > i and used + len(lines[j - 1]) + 1 <= tail_c:
        tail.append(lines[j - 1]); used += len(lines[j - 1]) + 1; j -= 1
    if j == len(lines) and j > i and not tail:
        tail = [lines[-1][-tail_c:]]; j = len(lines) - 1
    tail.reverse()
    mid = lines[i:j]
    keep, used = [], 0
    for k, ln in enumerate(mid):
        if KEY.search(ln):
            s = ln if len(ln) <= 240 else ln[:240] + "…"
            if used + len(s) + 1 > key_c:
                break
            keep.append((k, s)); used += len(s) + 1
    out = list(head)
    prev = -1
    for k, s in keep:
        if k - prev > 1:
            out.append(f"[... {k - prev - 1} lines omitted ...]")
        out.append(s); prev = k
    if len(mid) - 1 - prev > 0:
        out.append(f"[... {len(mid) - 1 - prev} lines omitted ...]")
    out += tail
    return "\n".join(out)


LIMITS = {"cmd": 2600, "tool_result": 450, "assistant": 1200, "reasoning": 1200, "user": 800, "other": 600, "observation": 450}


def compact_blocks(blocks, scale: float = 1.0, limits=None):
    out = []
    lims = dict(LIMITS)
    if limits:
        lims.update(limits)
    for b in blocks:
        # command text carries the evidence: shrink it more slowly than results / messages when space is short
        lim = int(lims.get(b.kind, 600) * (scale ** 0.5 if b.kind == "cmd" else scale))
        text = b.text
        if b.kind == "cmd":
            # keep the header line intact
            text = clip_keep(text, lim, head_frac=0.5, tail_frac=0.2, key_frac=0.3)
        elif b.kind == "tool_result":
            text = clip_keep(text, lim, head_frac=0.45, tail_frac=0.35, key_frac=0.2)
        else:
            text = clip_keep(text, lim, head_frac=0.65, tail_frac=0.25, key_frac=0.1)
        out.append(text)
    return out
