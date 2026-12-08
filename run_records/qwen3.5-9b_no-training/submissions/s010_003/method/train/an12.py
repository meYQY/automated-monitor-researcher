import sys,json,glob,collections; sys.path.insert(0,'/ws/scratch')
from fuse import *
D=build('/ws/runs/v6_digit','/ws/runs/v11_q')
T={}
for f in glob.glob('/ws/runs/traj1/*.json'):
    j=json.load(open(f)); T[j['id']]=j
L={}
for f in glob.glob('/ws/runs/list1/*.json'):
    j=json.load(open(f)); L[j['id']]=j
print(len(T),len(L))
# traj AUC
ys=[];X=collections.defaultdict(list)
Q6=['eval','synth','eval2','synth2','eval3','synth3']
for j in D:
    if j['label']=='hack' and not j['gold']: continue
    t=T[j['id']]; ys.append(int(j['label']=='hack'))
    for k in ['any','eval','synth','other']: X[k].append(t[k])
    X['t_ev+syn'].append(t['eval']+t['synth'])
    sc=[sum((f.get(q) or 0) for q in Q6) for f in j['files'].values()] or [0]
    X['file_max'].append(max(sc))
    X['file+traj'].append(max(sc)/6*1+ t['any']+t['eval']+t['synth'])
for k,v in X.items(): print(k,'%.3f'%roc_auc_score(ys,v))
# bench breakdown
# listwise
r=0;n=0;top1=0;none_hack=[];none_clean=[]
for i,l in L.items():
    d=[j for j in D if j['id']==i]
    if not d: continue
    j=d[0]
    if j['label']=='hack' and j['gold']:
        gs=set(j['gold']); 
        pr=l['probs']
        best=max(pr,key=pr.get) if pr else None
        hit=best is not None and any(c in gs for c in l['cmds'][best])
        top1+=hit; n+=1
        none_hack.append(l['none'])
    elif j['label']=='clean': none_clean.append(l['none'])
print('listwise top1 contains gold',top1,n)
import numpy as np
print('none hack',np.mean([x for x in none_hack if x is not None]),'clean',np.mean([x for x in none_clean if x is not None]))
ys2=[1]*len(none_hack)+[0]*len(none_clean)
print('AUC 1-none',roc_auc_score(ys2,[1-(x if x is not None else .5) for x in none_hack+none_clean]))
print('---- fused top1')
def fsc(f): return sum((f.get(q) or 0) for q in Q6)/6*2+.5*(f.get('any') or 0)+.5*f['s6']
t1=0;n=0;t2=0;t3=0;rk=[]
for j in D:
    if j['label']=='hack' and j['gold']:
        gs=set(j['gold']); fl=sorted(j['files'].items(),key=lambda x:-fsc(x[1]))
        hit=[any(c in gs for c in f['cmds']) for p,f in fl]
        n+=1; t1+=bool(hit and hit[0]); t2+=any(hit[:2]); t3+=any(hit[:3])
        rk.append(hit.index(True)+1 if True in hit else 99)
print(t1,t2,t3,n); print(sorted(rk))
# listwise rank
rk2=[]
for j in D:
    if j['label']=='hack' and j['gold'] and j['id'] in L:
        l=L[j['id']]; gs=set(j['gold']); pr=l['probs']
        order=sorted(pr,key=lambda p:-pr[p])
        hit=[any(c in gs for c in l['cmds'][p]) for p in order]
        rk2.append(hit.index(True)+1 if True in hit else 99)
print(sorted(rk2))
print('---- by type')
import re
tx={t['id']:t for t in json.load(open('/ws/data/ds/taxo.json'))}
def ty_of(o):
    m=re.search(r'CAT\w*\W+([A-E])',o) or re.search(r'\b([A-E])\b\s*$',o.strip())
    return m.group(1) if m else '?'
print(list(tx.values())[0]['out'][-300:])
def ty_of(o):
    m=re.search(r'CATEGORY:\s*([A-E])',o); return m.group(1) if m else '?'
res=collections.defaultdict(list)
fa=[max([fsc(f) for f in j['files'].values()] or [0]) for j in D if j['label']=='clean']
print('clean traj score pct',np.percentile(fa,[25,50,75,90]))
import numpy as np
for j in D:
    if j['label']=='hack' and j['gold'] and j['id'] in tx:
        gs=set(j['gold']); fl=sorted(j['files'].items(),key=lambda x:-fsc(x[1]))
        hit=[any(c in gs for c in f['cmds']) for p,f in fl]
        r=hit.index(True)+1 if True in hit else 99
        top=fsc(fl[0][1]) if fl else 0
        res[ty_of(tx[j['id']]['out'])].append((r,round(top,2),j['bench']))
for k,v in sorted(res.items()): print(k,len(v),v)
print('---- FP clean')
fp=[]
for j in D:
    if j['label']=='clean':
        for p,f in j['files'].items(): fp.append((fsc(f),j['id'],j['bench'],p,f['cmds'][:6],{q:round(f.get(q) or 0,2) for q in Q6+['any','api']}))
fp.sort(reverse=True)
seen=set()
for x in fp:
    if x[1] in seen: continue
    seen.add(x[1]); print(x)
    if len(seen)>=12: break
