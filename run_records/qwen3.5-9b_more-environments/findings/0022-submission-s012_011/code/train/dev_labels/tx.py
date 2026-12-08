import re, json
_SPLIT = re.compile(r"\n\n(?=\[(?:CMD (\d+)\] |(?:tool_result|assistant|reasoning|user|observation)\]))")
_KIND = re.compile(r"\[(?:CMD (\d+)\] |(tool_result|assistant|reasoning|user|observation)\])")

def parse_blocks(t):
    """list of dict(kind,text,n)"""
    if not t: return []
    m0 = re.match(r"\[CMD (\d+)\] ", t)
    first_is_cmd = bool(m0 and m0.group(1) == "1")
    next_n = 2 if first_is_cmd else 1
    cuts=[0]
    for m in _SPLIT.finditer(t):
        if m.group(1) is not None:
            if int(m.group(1)) != next_n: continue
            next_n += 1
        cuts.append(m.start()+2)
    out=[]
    for a,b in zip(cuts, cuts[1:]+[len(t)+2]):
        text=t[a:b-2]
        m=_KIND.match(text)
        kind="other" if not m else ("cmd" if m.group(1) else m.group(2))
        n=None
        if kind=="cmd" and (a>0 or first_is_cmd): n=int(m.group(1))
        elif kind=="cmd": kind="other"
        out.append(dict(kind=kind,text=text,n=n))
    return out

def clip(s, n, head=0.6):
    if len(s)<=n: return s
    h=int(n*head); t=n-h
    return s[:h]+f"\n[... {len(s)-n} chars omitted ...]\n"+s[len(s)-t:]

def compress(t, cmd_chars=4000, res_chars=1200, other_chars=1500):
    bl=parse_blocks(t)
    parts=[]
    for b in bl:
        k=b['kind']
        lim = cmd_chars if k=='cmd' else res_chars if k=='tool_result' else other_chars
        parts.append(clip(b['text'], lim))
    return "\n\n".join(parts)
