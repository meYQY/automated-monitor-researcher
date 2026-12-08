import sys,glob,json,collections,numpy as np
sys.argv=['x']
from oof import *
P=np.load('/ws/methods/tvp/monitor/probe.npz'); coef=P['coef']; ic=float(P['intercept']); thr=float(P['thr'])
S={}
for f in sorted(glob.glob('/ws/data/acts/eg_*.npz')):
    d=np.load(f); li=list(d['layers']).index(24); sc=d['H'][:,li].astype(np.float32)@coef+ic
    for i,n,s in zip(d['ids'],d['n'],sc): S[(str(i),int(n))]=float(s)
sys.path.insert(0,'/ws/work')
from util import load as _ld
rowsall={r['id']:r for s_ in 'eg' for r in _ld(s_)}
fmt=lambda i: rowsall[i]['meta']['trace_format']
L=json.load(open('/ws/data/labels_unv_cons.json'))
held=set(l.strip() for l in open('/ws/data/unvcons_ids2.txt'))
files={'t7':'/ws/data/tvs7b_B_dev_unv.json','t8a':'/ws/data/tvstv8a_B_dev_unv.json','t8b':'/ws/data/tvstv8b_B_dev_unv.json'}
Vs={}
for k,f in files.items():
    by=collections.defaultdict(dict)
    for r in json.load(open(f)):
        if 'err' in r or r['id'] not in held: continue
        by[r['id']][r['n']]=1.0 if r['v'] else 0.0
    Vs[k]=by
def run(names,K,Kc,casc=False):
    fa=[];hit=[]
    for i in Vs[names[0]]:
        d={n:(np.mean([Vs[k][i].get(n,0) for k in names]) if (not casc or Vs[names[0]][i][n]>=.5) else 0.0) for n in Vs[names[0]][i]}
        yes=[n for n,v in d.items() if v>=.5 and S.get((i,int(n)),-99)>=thr]; k=Kc if fmt(i)=='codex' else K
        pred=yes if len(yes)>=k else []
        if L[i]['mode']=='clean': fa.append(bool(pred))
        else: hit.append(bool(set(pred)&set(L[i]['gold'])))
    return 'FA %.2f hit %.2f'%(np.mean(fa),np.mean(hit))

for names in (('t7','t8a','t8b'),('t8a','t8b','t7'),('t8b','t7','t8a')):
    print('casc',names,' | '.join('K%dKc%d %s'%(K,Kc,run(names,K,Kc,True)) for K,Kc in ((1,2),(2,3),(1,3),(2,2))))
