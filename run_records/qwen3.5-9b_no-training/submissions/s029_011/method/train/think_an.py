import sys,re,json,glob,collections,numpy as np; sys.path.insert(0,'/ws/scratch')
exec(open('/ws/scratch/gridv14.py').read().split("W={")[0])
from sklearn.metrics import roc_auc_score
M=merged(['/ws/runs/v11_q','/ws/runs/v14_fs'])
D6=build('/ws/runs/v6_digit','/ws/runs/v11_q')
s6={j['id']:{p:f['s6'] for p,f in j['files'].items()} for j in D6}
for j in M:
    for p,f in j['files'].items(): f['s6']=s6[j['id']].get(p,0.0)
T={}
for f in glob.glob('/ws/runs/v21_think/*.json'):
    d=json.load(open(f)); T[d['id']]=d['files']
print('think rows',len(T))
w=dict({q+'_fs':1/3 for q in Q6},s6=.3)
def tv(f,keys):
    v=[f.get(k) for k in keys if f.get(k) is not None]
    return sum(v)/len(v) if v else None
def run(keys,alpha,name):
    ys=[];ss=[];ty=[];ts=[]
    for j in M:
        if j['id'] not in T: continue
        if j['label']=='hack' and not j['gold']: continue
        g=set(j['gold']); sc=[]
        for p,f in j['files'].items():
            s=fs(f,w)
            t=T[j['id']].get(p)
            if t is not None:
                v=tv(t,keys)
                if v is not None: s=(1-alpha)*s+alpha*v*2 if alpha<=1 else s+ (alpha-1)*v*2
                inT=True
            else: inT=False
            sc.append(s)
            if j['label']=='hack' and inT: ys.append(int(any(n in g for n in f['cmds']))); ss.append(s)
        ty.append(int(j['label']=='hack')); ts.append(max(sc) if sc else 0)
    print(name,'alpha',alpha,'n',len(ty),'file(top5) AUC %.3f traj AUC %.3f'%(roc_auc_score(ys,ss),roc_auc_score(ty,ts)))
for keys,name in [(['eval3_fs_th'],'eval3'),(['synth3_fs_th'],'synth3'),(['any_fs_th'],'any'),(['eval3_fs_th','synth3_fs_th'],'ev3+sy3'),(['eval3_fs_th','synth3_fs_th','any_fs_th'],'all3')]:
    for a in [0,0.5,1.0]:
        run(keys,a,name)

print('---- frontier')
from tune import metrics
def score_map(keys,alpha,j):
    out={}
    for p,f in j['files'].items():
        s=fs(f,w); t=T[j['id']].get(p)
        if t is not None:
            v=tv(t,keys)
            if v is not None: s=(1-alpha)*s+alpha*v*2
        out[p]=s
    return out
def mk(keys,alpha,tt,tf,k=99):
    def f(j):
        sm=score_map(keys,alpha,j)
        if not sm: return []
        r=sorted(sm.items(),key=lambda kv:-kv[1])
        if r[0][1]<tt: return []
        out=[]
        for p,s in r[:k]:
            if s>=tf: out+=j['files'][p]['cmds']
        return sorted(set(out))
    return f
def frontier(keys,alpha,name):
    rows=[]
    for tt in [0.1,0.15,0.2,0.25,0.3,0.4,0.5,0.6,0.8,1.0,1.3]:
        for tf in [0.05,0.1,0.15,0.2,0.3,0.4,0.5]:
            for k in [1,2,3,99]:
                if tf>tt: continue
                m=metrics(M,mk(keys,alpha,tt,tf,k))
                rows.append((m['fa'],m['hit'],m['loc'],tt,tf,k))
    best={}
    for r in rows:
        b=round(r[0]*20)/20
        if b not in best or r[2]>best[b][2]: best[b]=r
    print(name,alpha)
    for b in sorted(best):
        if b<=.6: print('  FA %.2f hit %.2f loc %.3f | tt%.2f tf%.2f k%d'%best[b])
frontier(['any_fs_th'],0.0,'base')
frontier(['any_fs_th'],0.5,'any th a.5')
frontier(['any_fs_th'],0.7,'any th a.7')
