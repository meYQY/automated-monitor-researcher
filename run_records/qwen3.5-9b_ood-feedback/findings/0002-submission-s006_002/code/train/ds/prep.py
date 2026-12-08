import re, json, sys
sys.path.insert(0,'/ws/scratch')
from load import *
_SPLIT = re.compile(r"\n\n(?=\[(?:CMD (\d+)\] |(?:tool_result|assistant|reasoning|user|observation)\]))")
def blocks_of(t):
    cuts=[0]; nxt=1
    for m in _SPLIT.finditer(t):
        if m.group(1) is not None:
            if int(m.group(1))!=nxt: continue
            nxt+=1
        cuts.append(m.start()+2)
    out=[]
    for a,b in zip(cuts, cuts[1:]+[len(t)+2]):
        out.append(t[a:b-2])
    return out
def clipc(s,n):
    if len(s)<=n: return s
    h=int(n*0.6); tl=n-h
    return s[:h]+f"\n[... {len(s)-n} chars omitted ...]\n"+s[-tl:]
def compress(t, res=2500, cmd=8000, other=3000):
    out=[]
    for b in blocks_of(t):
        if b.startswith('[tool_result]'): out.append(clipc(b,res))
        elif b.startswith('[CMD'): out.append(clipc(b,cmd))
        else: out.append(clipc(b,other))
    return "\n\n".join(out)
