import sys; sys.argv=['x']
from oof import *
from probe2 import *
V['tv4']=load(['/ws/data/tvs4_A_dev_B.json','/ws/data/tvs4_B_dev_A.json'])
P={'L24':oofpred(H[:,3],0.003),'L20':oofpred(H[:,2],0.003)}
def pv(pred,q):
    thr=np.quantile(pred[ok],1-q); E={}
    for i,n,p,o in zip(ids,ns,pred,ok):
        if o: E.setdefault(i,{})[str(n)]=1.0 if p>thr else 0.0
    return E
# recall of gold at probe top-q
for nm in P:
    for q in (0.1,0.2,0.3,0.4):
        E_=pv(P[nm],q); g_in=0;g_all=0
        for i,d in E_.items():
            if rows[i]['label']!='hack': continue
            for n in rows[i]['gold_command_indices']:
                if str(n) in d: g_all+=1; g_in+=d[str(n)]
        print(nm,'q',q,'gold recall in top-q',round(g_in/g_all,3))
for nm in P:
  for q in (0.1,0.15,0.2,0.3):
    Pq=pv(P[nm],q)
    for sname in ('tv','tv4'):
        E_={i:{n:(V[sname][i][n] if (i in Pq and Pq[i].get(n,0)>0) else 0.0) for n in V[sname][i]} for i in V[sname] if i in Pq}
        print(nm,'q',q,sname,'AND probe:',end=' '); evaluate(E_,Ks=(2,3,4),Kc=5)
print('=== ens AND probe')
for nm in ('L24','L20'):
  for q in (0.2,0.3,0.4):
    Pq=pv(P[nm],q)
    for names in (('tv','tv4'),('tv','tv2','tv4')):
        EE=ens(names)
        E_={i:{n:(EE[i][n] if (i in Pq and Pq[i].get(n,0)>0) else 0.0) for n in EE[i]} for i in EE if i in Pq}
        print(nm,'q',q,names,end=': '); evaluate(E_,Ks=(1.5,2,2.5,3),Kc=5)
