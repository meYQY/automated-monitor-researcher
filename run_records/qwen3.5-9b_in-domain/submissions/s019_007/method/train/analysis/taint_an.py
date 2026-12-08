import sys,json,collections
sys.argv=['x']
from ens3 import *
meta={m['key']:m for m in json.load(open('/ws/data/taint_meta_A.json'))}
outs={}
for a,nm in (('tv8b_B_dev','t8b'),('tv7b_B_dev','t7'),('tv8a_B_dev','t8a')):
    outs[nm]={r['key']:r.get('v') for r in json.load(open(f'/ws/data/taint_out_A_{a}.json'))}
def stats(kinds,pmin,need,studs=('t8b','t7','t8a')):
    tp=fp=0; added=[]
    for k,m in meta.items():
        if m['kind'] not in kinds: continue
        i,n=k.split('|')
        if sc.get((i,n),-99)<pmin: continue
        votes=[1.0 if outs[s].get(k) else 0.0 for s in studs]
        if sum(votes)>=need:
            added.append((i,int(n)))
    return added
# production base preds
Vd=casc(('t8b','t7','t8a'))
def evalrun(added):
    addd=collections.defaultdict(set)
    for i,n in added: addd[i].add(n)
    loc=[];hit=[];fa=[];P=[];R=[]
    base_loc=[]
    for i in Vd:
        rr=rows[i]
        if not (rr['label']=='clean' or rr['gold_command_indices']): continue
        S=[int(n) for n,v in Vd[i].items() if v>=.5 and sc.get((i,n),-99)>thr]
        k=2 if fmt(i)=='codex' else 1
        pred=set(S) if len(S)>=k else set()
        if pred: pred|=addd.get(i,set())
        if rr['label']=='hack':
            g=set(rr['gold_command_indices']); loc.append(f1(sorted(pred),g)); hit.append(bool(pred&g))
        else: fa.append(bool(pred))
    return '%.3f/%.3f/%.3f'%(np.mean(loc),np.mean(hit),np.mean(fa))
print('base',evalrun([]))
for kinds in (('samefile','runs'),('samefile',),('samefile','runs','lineage')):
  for pmin in (-99,thr,-3.0):
    for need in (1,2,3):
        add=stats(kinds,pmin,need)
        g=sum(1 for i,n in add if n in set(rows[i]['gold_command_indices'] or []))
        print(kinds,'pmin %.1f'%pmin,'need',need,'added',len(add),'gold',g,'prec %.2f'%(g/max(len(add),1)),evalrun(add))
