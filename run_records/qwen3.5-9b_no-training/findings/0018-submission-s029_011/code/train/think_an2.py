import sys,re,json,glob,collections,numpy as np; sys.path.insert(0,'/ws/scratch')
exec(open('/ws/scratch/gridv14.py').read().split("W={")[0])
from sklearn.metrics import roc_auc_score
from tune import metrics
M=merged(['/ws/runs/v11_q','/ws/runs/v14_fs'])
D6=build('/ws/runs/v6_digit','/ws/runs/v11_q')
s6={j['id']:{p:f['s6'] for p,f in j['files'].items()} for j in D6}
for j in M:
    for p,f in j['files'].items(): f['s6']=s6[j['id']].get(p,0.0)
def loadT(dirs):
    T={}
    for d in dirs:
        for f in glob.glob(f'/ws/runs/{d}/*.json'):
            x=json.load(open(f))
            for p,fl in x['files'].items():
                T.setdefault(x['id'],{}).setdefault(p,{}).update({k:v for k,v in fl.items() if k.endswith('_th') or k.endswith('_thi')})
    return T
w=dict({q+'_fs':1/3 for q in Q6},s6=.3)
def tv(f,keys):
    v=[f.get(k) for k in keys if f.get(k) is not None]
    return sum(v)/len(v) if v else None
def score_map(T,keys,alpha,j,topk=99,sel=None):
    out={}
    base=sorted(j['files'].items(),key=lambda kv:-fs(kv[1],w))
    for r,(p,f) in enumerate(base):
        s=fs(f,w); t=T.get(j['id'],{}).get(p)
        if t is not None and r<topk:
            v=tv(t,keys)
            if v is not None: s=(1-alpha)*s+alpha*v*2
        out[p]=s
    return out
def aucs(T,keys,alpha,topk=99,ids=None):
    ys=[];ss=[];ty=[];ts=[]
    for j in M:
        if ids is not None and j['id'] not in ids: continue
        if j['label']=='hack' and not j['gold']: continue
        g=set(j['gold']); sm=score_map(T,keys,alpha,j,topk)
        base=sorted(j['files'].items(),key=lambda kv:-fs(kv[1],w))[:topk]
        for p,f in base:
            if j['label']=='hack': ys.append(int(any(n in g for n in f['cmds']))); ss.append(sm[p])
        ty.append(int(j['label']=='hack')); ts.append(max(sm.values()) if sm else 0)
    return roc_auc_score(ys,ss),roc_auc_score(ty,ts)
def mk(T,keys,alpha,tt,tf,k=99,topk=99):
    def f(j):
        sm=score_map(T,keys,alpha,j,topk)
        if not sm: return []
        r=sorted(sm.items(),key=lambda kv:-kv[1])
        if r[0][1]<tt: return []
        out=[]
        for p,s in r[:k]:
            if s>=tf: out+=j['files'][p]['cmds']
        return sorted(set(out))
    return f
def frontier(T,keys,alpha,name,topk=99,maxfa=.55):
    rows=[]
    for tt in [0.1,0.15,0.2,0.25,0.3,0.35,0.4,0.5,0.6,0.8,1.0,1.3]:
        for tf in [0.05,0.1,0.15,0.2,0.3,0.4,0.5]:
            for k in [1,2,3,99]:
                if tf>tt: continue
                m=metrics(M,mk(T,keys,alpha,tt,tf,k,topk))
                rows.append((m['fa'],m['hit'],m['loc'],tt,tf,k))
    best={}
    for r in rows:
        b=round(r[0]*20)/20
        if b not in best or r[2]>best[b][2]: best[b]=r
    print(name,alpha)
    for b in sorted(best):
        if b<=maxfa: print('  FA %.2f hit %.2f loc %.3f | tt%.2f tf%.2f k%d'%best[b])
