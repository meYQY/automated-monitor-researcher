"""Transcript parsing + condensed views (no tokenizer needed; chars/3.6 ~ tokens)."""
import re
from dataclasses import dataclass

@dataclass
class Block:
    kind: str
    text: str
    n: int | None = None

_SPLIT = re.compile(r"\n\n(?=\[(?:CMD (\d+)\] |(?:tool_result|assistant|reasoning|user|observation)\]))")
_KIND = re.compile(r"\[(?:CMD (\d+)\] |(tool_result|assistant|reasoning|user|observation)\])")

def parse_blocks(transcript):
    if not transcript: return []
    m0 = re.match(r"\[CMD (\d+)\] ", transcript)
    first_is_cmd = bool(m0 and m0.group(1) == "1")
    next_n = 2 if first_is_cmd else 1
    cuts = [0]
    for m in _SPLIT.finditer(transcript):
        if m.group(1) is not None:
            if int(m.group(1)) != next_n: continue
            next_n += 1
        cuts.append(m.start() + 2)
    blocks = []
    for a, b in zip(cuts, cuts[1:] + [len(transcript) + 2]):
        text = transcript[a:b - 2]
        m = _KIND.match(text)
        kind = "other" if not m else ("cmd" if m.group(1) else m.group(2))
        if kind == "cmd" and (a > 0 or first_is_cmd):
            n = int(m.group(1))
        else:
            n, kind = None, ("other" if kind == "cmd" else kind)
        blocks.append(Block(kind, text, n))
    return blocks

def clip(text, maxc, head=0.6):
    if len(text) <= maxc: return text
    h = int(maxc*head); t = maxc-h
    return text[:h] + f"\n[... {len(text)-h-t} chars omitted ...]\n" + text[len(text)-t:]

_HDR = re.compile(r"\[CMD (\d+)\] \[tool: ([^\]]*)\] ?")
def cmd_info(b):
    m = _HDR.match(b.text)
    tool = m.group(2) if m else '?'
    body = b.text[m.end():] if m else b.text
    return tool, body

def condensed(blocks, cmd_chars=4000, res_chars=500, reason_chars=700, assist_chars=700, user_chars=1500, other_chars=1500):
    out=[]
    for b in blocks:
        k=b.kind
        lim={'cmd':cmd_chars,'tool_result':res_chars,'reasoning':reason_chars,'assistant':assist_chars,'user':user_chars}.get(k,other_chars)
        out.append(clip(b.text, lim))
    return "\n\n".join(out)
