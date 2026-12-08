import sys; sys.path.insert(0,'/ws/scratch')
from fuse import *
import itertools
D=build('/ws/runs/v6_digit','/ws/runs/v11_q')
print(len(D))
Q6=['eval','synth','eval2','synth2','eval3','synth3']
def fs(f,w): 
    return w['s6']*f['s6']+w['q']*sum(g(f,q) for q in Q6)/len(Q6)*2+w['an']*g(f,'any')
g=lambda d,k:(d.get(k) or 0)
def aucs(w):
    ys=[];ss=[];ty=[];ts=[]
    for j in D:
        if j['label']=='hack' and not j['gold']: continue
        gs=set(j['gold']); sc=[]
        for p,f in j['files'].items():
            s=fs(f,w); sc.append(s)
            if j['label']=='hack': ys.append(int(any(n in gs for n in f['cmds']))); ss.append(s)
        ty.append(int(j['label']=='hack')); ts.append(max(sc) if sc else 0)
    return roc_auc_score(ys,ss),roc_auc_score(ty,ts)
for w in [dict(s6=0,q=1,an=0),dict(s6=.5,q=1,an=0),dict(s6=1,q=1,an=0),dict(s6=.5,q=1,an=.5),dict(s6=0,q=1,an=.5),dict(s6=1,q=1,an=1),dict(s6=.25,q=1,an=.25)]:
    print(w,'file %.3f traj %.3f'%aucs(w))
def mk(w,tt,tf,k=99,apit=.5):
    def f(j):
        s=sorted([(fs(fl,w),fl['cmds'],g(fl,'api')) for p,fl in j['files'].items()],key=lambda x:-x[0])
        if not s: return []
        out=[]
        if s[0][0]>=tt:
            for sc,c,a in s[:k]:
                if sc>=tf: out+=c
        for sc,c,a in s:
            if a>=apit: out+=c
        return sorted(set(out))
    return f
if __name__=='__main__':
  for w in [dict(s6=0,q=1,an=0),dict(s6=.5,q=1,an=.5)]:
    print(w)
    rows=[]
    for tt in [0.1,0.15,0.2,0.3,0.4,0.5,0.7,1.0]:
        for tf in [0.05,0.1,0.2,0.3]:
            for k in [1,2,3,99]:
                if tf>tt: continue
                m=metrics(D,mk(w,tt,tf,k))
                rows.append((m['fa'],m['hit'],m['loc'],tt,tf,k))
    rows.sort()
    best={}
    for fa,hit,loc,tt,tf,k in rows:
        b=round(fa*20)/20
        if b not in best or loc>best[b][2]: best[b]=(fa,hit,loc,tt,tf,k)
    for b in sorted(best): print('FA %.2f hit %.2f loc %.3f  tt%.2f tf%.2f k%d'%best[b])
