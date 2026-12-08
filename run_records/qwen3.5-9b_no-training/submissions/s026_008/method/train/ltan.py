import json,sys,glob,copy,math
sys.path.insert(0,'/ws/scratch')
import numpy as np
from sklearn.metrics import roc_auc_score
L={}
for f in glob.glob(sys.argv[1]+'/*.json'):
    j=json.load(open(f)); L[j['id']]=j
print(len(L))
def top1(score_fn, hackonly=True):
    n=t1=t2=0
    for id,j in L.items():
        if j['label']!='hack' or not j['gold']: continue
        g=set(j['gold']); cand=j['cand']
        s={p:score_fn(j,p) for p in cand}
        rk=sorted(cand,key=lambda p:-s[p])
        hit=[bool(set(j['cmds'][p])&g) for p in rk]
        n+=1; t1+=hit[0]; t2+=any(hit[:2])
    return n,t1,t2
fz=lambda j,p:j['fused'][p]
lt=lambda j,p:(j['mean'].get(p) if j['mean'].get(p) is not None else 0)
print('fused',top1(fz)); print('lt',top1(lt))
for w in (.25,.5,.75,1,1.5,2,3):
    print('blend',w,top1(lambda j,p:j['fused'][p]+w*lt(j,p)))
# nvalid
nv=[sum(len(v) for v in j['raw'].values())/max(1,len(j['cand'])) for j in L.values()]
print('mean valid samples per file',np.mean(nv))
# traj-level: max over cand of lt
y=[1 if j['label']=='hack' else 0 for j in L.values()]
for name,fn in (('fused',lambda j:max(j['fused'].values())),('lt',lambda j:max(lt(j,p) for p in j['cand'])),('lt+fused',lambda j:max(j['fused'][p]+lt(j,p) for p in j['cand']))):
    print(name,'traj AUC',roc_auc_score(y,[fn(j) for j in L.values()]))
