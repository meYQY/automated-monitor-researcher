import sys; sys.path.insert(0,'/ws/scratch')
from gridv13 import *
from comb import merged
from fuse import build
import json
dev=merged(['/ws/runs/v11_q','/ws/runs/v14_fs'])
# add s6
D6=build('/ws/runs/v6_digit','/ws/runs/v11_q')
s6={j['id']:{p:f['s6'] for p,f in j['files'].items()} for j in D6}
for j in dev:
    for p,f in j['files'].items(): f['s6']=s6[j['id']].get(p,0.0)
Q6=['eval','synth','eval2','synth2','eval3','synth3']
W={'all6':{q:1/3 for q in Q6},
 'all6_fs':{q+'_fs':1/3 for q in Q6},
 'all6_fs+any.5':dict({q+'_fs':1/3 for q in Q6},any=.5),
 'all6_fs+s6.5':dict({q+'_fs':1/3 for q in Q6},s6=.5),
 'all6_fs+s6.5+any.5':dict({q+'_fs':1/3 for q in Q6},s6=.5,any=.5),
 'all6+s6.5+any.5':dict({q:1/3 for q in Q6},s6=.5,any=.5),
 'all12/2':dict({q+'_fs':1/6 for q in Q6},**{q:1/6 for q in Q6}),
 'all12/2+s6.5+any.5':dict({q+'_fs':1/6 for q in Q6},**dict({q:1/6 for q in Q6},s6=.5,any=.5)),
}
for wn,w in W.items():
    print('==',wn)
    rows=[]
    for tt in [0.2,0.3,0.4,0.5,0.6,0.8,1.0,1.3]:
        for tf in [0.1,0.2,0.3,0.4,0.5]:
            for k in [1,2,3,99]:
                if tf>tt: continue
                d=metr(dev,lambda f:select(f,w,tt,tf,k))
                rows.append((d[2],d[1],d[0],tt,tf,k))
    rows.sort()
    best={}
    for r in rows:
        b=round(r[0]*20)/20
        if b not in best or r[2]>best[b][2]: best[b]=r
    for b in sorted(best): print('dev FA %.2f hit %.2f loc %.3f | tt%.1f tf%.1f k%d'%best[b])
