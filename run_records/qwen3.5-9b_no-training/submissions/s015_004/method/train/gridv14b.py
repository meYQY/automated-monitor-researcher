import sys; sys.path.insert(0,'/ws/scratch')
exec(open('/ws/scratch/gridv14.py').read().split("W={")[0])
from sklearn.metrics import roc_auc_score
def aucs(w):
    ys=[];ss=[];ty=[];ts=[]
    for j in dev:
        if j['label']=='hack' and not j['gold']: continue
        gs=set(j['gold']);sc=[]
        for p,f in j['files'].items():
            s=fs(f,w);sc.append(s)
            if j['label']=='hack': ys.append(int(any(n in gs for n in f['cmds'])));ss.append(s)
        ty.append(int(j['label']=='hack'));ts.append(max(sc) if sc else 0)
    return roc_auc_score(ys,ss),roc_auc_score(ty,ts)
res=[]
for w6 in [0,.25,.5,1,1.5,2,3]:
    for wa in [0,.5]:
        for base in ['fs','mix']:
            if base=='fs': w={q+'_fs':1/3 for q in Q6}
            else: w=dict({q+'_fs':1/6 for q in Q6},**{q:1/6 for q in Q6})
            w=dict(w,s6=w6,any=wa)
            fa,ta=aucs(w)
            # best loc at FA<=.3 and FA<=.4
            best={}
            for tt in [0.2,0.3,0.4,0.5,0.6,0.8,1.0,1.3,1.6,2.0]:
                for tf in [0.1,0.2,0.3,0.4,0.5,0.6,0.8]:
                    for k in [2,3,99]:
                        if tf>tt: continue
                        d=metr(dev,lambda f:select(f,w,tt,tf,k))
                        for cap in (.3,.4):
                            if d[2]<=cap+1e-9 and (cap not in best or d[0]>best[cap][0]): best[cap]=(d[0],d[1],d[2],tt,tf,k)
            print(base,'w6',w6,'any',wa,'fileAUC %.3f trajAUC %.3f'%(fa,ta),{c:tuple(round(x,3) for x in b) for c,b in best.items()},flush=True)
