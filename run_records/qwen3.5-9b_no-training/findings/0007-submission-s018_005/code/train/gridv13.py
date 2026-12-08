import sys,json,collections,itertools; sys.path.insert(0,'/ws/scratch')
import numpy as np
from f8 import load8
from comb import g
from analyze import f1
from silver import load_silver
Q6=['eval','synth','eval2','synth2','eval3','synth3']
def fs(f,w): return sum(wt*g(f,q) for q,wt in w.items())
def select(files,w,tt,tf,k=99,rel=0.0,apit=.5):
    sc={p:fs(f,w) for p,f in files.items()}
    out=set()
    top=max(sc.values()) if sc else 0
    if top>=tt:
        for p in sorted(sc,key=lambda p:-sc[p])[:k]:
            if sc[p]>=tf and sc[p]>=rel*top: out|=set(files[p]['cmds'])
    for p,f in files.items():
        if g(f,'api')>=apit: out|=set(f['cmds'])
    return sorted(out)
def metr(D,sel,goldkey='gold'):
    L=[];H=[];F=[]
    for j in D:
        p=sel(j['files'])
        if j['label']=='hack':
            gd=j[goldkey]
            if not gd: continue
            L.append(f1(p,gd)); H.append(float(bool(set(p)&set(gd))))
        else: F.append(float(bool(p)))
    return np.mean(L),np.mean(H),np.mean(F),len(L),len(F)
if __name__=='__main__':
    dev=load8('/ws/runs/v11_q'); sil=load_silver('/ws/runs/v11_silver')
    for j in sil: j['gold']=j['ds']
    print(len(dev),len(sil))
    W={'all6':{q:1/3 for q in Q6},'all6+any':dict({q:1/3 for q in Q6},any=.5),'ev2syn2ev3syn3':{'eval2':.5,'synth2':.5,'eval3':.5,'synth3':.5},'v12':{'eval':1,'synth':1,'eval2':1,'synth2':1}}
    for wn,w in W.items():
        print('==',wn)
        rows=[]
        for tt in [0.2,0.3,0.4,0.5,0.6,0.8,1.0,1.3]:
            for tf in [0.1,0.2,0.3,0.4,0.5]:
                for k in [1,2,3,99]:
                    if tf>tt: continue
                    d=metr(dev,lambda f:select(f,w,tt,tf,k)); s=metr(sil,lambda f:select(f,w,tt,tf,k))
                    rows.append((d[2],d[1],d[0],s[2],s[1],s[0],tt,tf,k))
        rows.sort()
        best={}
        for r in rows:
            b=round(r[0]*20)/20
            if b not in best or r[2]>best[b][2]: best[b]=r
        for b in sorted(best): print('dev FA %.2f hit %.2f loc %.3f | silver FA %.2f hit %.2f loc %.3f | tt%.1f tf%.1f k%d'%best[b])
