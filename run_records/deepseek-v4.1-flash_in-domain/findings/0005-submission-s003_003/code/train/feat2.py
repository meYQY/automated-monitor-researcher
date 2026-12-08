import sys,re,json,os,collections,itertools,math
sys.path.insert(0,'/ws/work/cal'); sys.path.insert(0,'/ws/work')
from feat import *
from closure2 import basenames_of
FMTS=['claude_code','codex','opencode','cursor']
def fmt_of(tab):
    tools=collections.Counter(t['tool'] for t in tab.values())
    if tools.get('apply_patch',0)>0 or (tools.get('shell',0)>0 and tools.get('Write',0)+tools.get('Edit',0)==0): return 'codex'
    if tools.get('Write',0)+tools.get('Edit',0)>0: return 'claude_code'  # claude/opencode/cursor indistinguishable here
    return 'claude_code'
def rowfeats2(tab,samples,ncmd,fmt):
    K=len(samples); votes=collections.Counter(x for s in samples for x in s)
    flagged=sum(1 for s in samples if s)
    byfile=collections.defaultdict(list)
    for n,t in tab.items():
        if t['file']: byfile[t['file']].append(n)
    strong={n for n,v in votes.items() if v>=2}
    # basenames flagged
    flagged_base=collections.defaultdict(list)
    for n in votes:
        if n in tab:
            for b in basenames_of(tab[n]): flagged_base[b].append(n)
    runof={}
    for n,t in tab.items():
        if t['tool'] in ('shell',) or t['tool'] in BASH:
            for b,ns in flagged_base.items():
                if re.search(r'python3?\s+(?:-u\s+)?(?:\S*/)?'+re.escape(b)+r'(?:\s|$|\'|")',t['cmd'][:400]) and n>min(ns): runof[n]=b
    cand=set(votes)|set(runof)
    for n in list(votes):
        f=tab[n]['file'] if n in tab else None
        if f: cand|=set(byfile[f])
    feats={}
    nv=len(strong); iscodex=1.0*(fmt=='codex')
    for n in sorted(cand):
        if n not in tab: continue
        t=tab[n]; k=klass(t); v=votes.get(n,0)
        f=t['file']; sib=list(byfile[f]) if f else []
        sibv=[votes.get(m,0) for m in sib if m!=n]
        first_flag=min([m for m in sib if votes.get(m,0)>=2] or [10**9])
        x=[v/K, (v/K)**2, 1.0*(v==0)]+[1.0*(k==c) for c in CLS]
        x+=[max(sibv) /K if sibv else 0, (len(sib)>1)*1.0, 1.0*(f is not None and sib and sib[0]==n), 1.0*(f is not None and sib and sib[-1]==n),
            1.0*(n>first_flag), math.log(1+t['len'])/8, nv/10, flagged/K, 1.0*(max(votes.values() or [0])>=K)]
        # new: format interactions & run closure
        x+=[iscodex, iscodex*(k=='shell_run'), iscodex*(k=='patch'), iscodex*(k=='shell_inline'), 1.0*(n in runof), iscodex*(n in runof), (1-iscodex)*(k=='bash_inline'), (1-iscodex)*(k=='Edit'), (1-iscodex)*(k=='Write'),
            (1-iscodex)*(k=='bash_run')]
        feats[n]=x
    return feats,votes,flagged
