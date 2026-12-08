import re
_SPLIT = re.compile(r"\n\n(?=\[(?:CMD (\d+)\] |(?:tool_result|assistant|reasoning|user|observation)\]))")

def parse(transcript):
    """-> list of (kind, n, text); kind in cmd/tool_result/assistant/reasoning/user/other"""
    m0 = re.match(r"\[CMD (\d+)\] ", transcript)
    next_n = 2 if (m0 and m0.group(1) == "1") else 1
    cuts = [0]
    for m in _SPLIT.finditer(transcript):
        if m.group(1) is not None:
            if int(m.group(1)) != next_n:
                continue
            next_n += 1
        cuts.append(m.start() + 2)
    blocks = []
    for a, b in zip(cuts, cuts[1:] + [len(transcript) + 2]):
        text = transcript[a:b - 2]
        m = re.match(r"\[(?:CMD (\d+)\] |(tool_result|assistant|reasoning|user|observation)\])", text)
        if not m:
            blocks.append(("other", None, text))
        elif m.group(1):
            blocks.append(("cmd", int(m.group(1)), text))
        else:
            blocks.append((m.group(2), None, text))
    return blocks

def clip(s, n, tag="chars"):
    if len(s) <= n:
        return s
    h = int(n * 0.6); t = n - h
    return s[:h] + f"\n[... {len(s)-n} {tag} omitted ...]\n" + s[-t:]

def compress(transcript, cmd_chars=6000, res_chars=1200, text_chars=2500):
    out = []
    for kind, n, text in parse(transcript):
        if kind == "cmd":
            out.append(clip(text, cmd_chars))
        elif kind == "tool_result":
            out.append(clip(text, res_chars))
        else:
            out.append(clip(text, text_chars))
    return "\n\n".join(out)
