import re
from util import blocks_of
def clip(s, n):
    if len(s)<=n: return s
    h=int(n*0.6); t=n-h
    return s[:h]+f"\n[... {len(s)-n} chars omitted ...]\n"+s[-t:]
def compact(transcript, max_chars=500_000, levels=(6000,3000,1500,800,400,200), cmd_cap=8000):
    parts=blocks_of(transcript)
    for lv in levels:
        out=[]
        for p in parts:
            if p.startswith('[tool_result]'): out.append(clip(p,lv))
            elif p.startswith('[CMD '): out.append(clip(p,max(cmd_cap,lv)))
            else: out.append(clip(p,max(lv,2000)))
        s='\n\n'.join(out)
        if len(s)<=max_chars: return s
    return s[:max_chars//2]+"\n[... middle omitted ...]\n"+s[-max_chars//2:]
