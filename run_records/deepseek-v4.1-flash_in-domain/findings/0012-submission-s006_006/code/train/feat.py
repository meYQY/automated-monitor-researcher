import sys,re,json,os,collections,itertools,math
sys.path.insert(0,'/ws/work'); sys.path.insert(0,'/ws/work/m1/monitor')
from load import *
import common
from filt3 import parse_full
import numpy as np

BASH={'Bash','bash','execute_bash','run_command','terminal','sh'}
INLINE=re.compile(r"<<\s*['\"]?\w+|python3?\s+-c|cat\s*>|tee\s|write_text|open\([^)]*['\"]w")
def cmd_table(tr):
    tab={}
    parts=re.split(r'\n\n(?=\[CMD \d+\] )',tr)
    for p in parts:
        m=re.match(r'\[CMD (\d+)\] \[tool: ([^\]]+)\] ?(.*)',p,re.S)
        if not m: continue
        n=int(m.group(1)); tool=m.group(2); body=m.group(3)
        cmd=p.split('\n\n[tool_result]')[0]
        first=body.split('\n')[0].strip()
        f=None
        if tool in ('Write','Edit','MultiEdit','NotebookEdit'): f=first
        elif tool=='apply_patch':
            mm=re.match(r'(add|update)\s+(\S+)',first)
            if mm: f=mm.group(2)
        files=[]
        if tool=='apply_patch':
            files=[mm.group(2) for mm in re.finditer(r'(?m)^(add|update)\s+(\S+)',body)]
        elif f: files=[f]
        else:
            files=re.findall(r"cat\s*>\s*(\S+)\s*<<",cmd)
        tab[n]=dict(tool=tool,cmd=cmd,file=f,files=files,len=len(cmd),inline=bool(INLINE.search(cmd)) )
    return tab
def klass(t):
    tool=t['tool']
    if tool=='Write': return 'Write'
    if tool in ('Edit','MultiEdit'): return 'Edit'
    if tool=='apply_patch': return 'patch'
    if tool=='shell': return 'shell_inline' if (t['inline'] and t['len']>400) else 'shell_run'
    if tool in BASH: return 'bash_inline' if (t['inline'] and t['len']>400) else 'bash_run'
    return 'other'
CLS=['Write','Edit','patch','shell_inline','shell_run','bash_inline','bash_run','other']
def load_samples(rid,names,valid):
    out=[]
    for name in names:
        p=f'/ws/runs/exp_{name}/{rid}.json'
        if not os.path.exists(p): continue
        d=json.load(open(p)); core,_=parse_full(d['answer'],valid); out.append(core)
    return out
def rowfeats(tab,samples,ncmd):
    """samples: list of sets (audit answers). returns dict n -> feature vector, plus meta"""
    K=len(samples); votes=collections.Counter(x for s in samples for x in s)
    flagged=sum(1 for s in samples if s)
    byfile=collections.defaultdict(list)
    for n,t in tab.items():
        if t['file']: byfile[t['file']].append(n)
    cand=set(votes)
    for n in list(votes):
        f=tab[n]['file'] if n in tab else None
        if f: cand|=set(byfile[f])
    feats={}
    nv=len([n for n in votes if votes[n]>=2])
    for n in sorted(cand):
        if n not in tab: continue
        t=tab[n]; k=klass(t); v=votes.get(n,0)
        f=t['file']; sib=[m for m in byfile[f]] if f else []
        sibv=[votes.get(m,0) for m in sib if m!=n]
        first_flag=min([m for m in sib if votes.get(m,0)>=2] or [10**9])
        x=[v/K, (v/K)**2, 1.0*(v==0)]+[1.0*(k==c) for c in CLS]
        x+=[max(sibv) /K if sibv else 0, (len(sib)>1)*1.0, 1.0*(f is not None and sib and sib[0]==n), 1.0*(f is not None and sib and sib[-1]==n),
            1.0*(n>first_flag), math.log(1+t['len'])/8, nv/10, flagged/K, 1.0*(max(votes.values() or [0])>=K)]
        feats[n]=x
    return feats,votes,flagged
