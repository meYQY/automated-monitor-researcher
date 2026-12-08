import sys,json,collections,re
sys.path.insert(0,'/ws/exp'); sys.path.insert(0,'/ws/methods/m5/monitor')
from common_ds import *
import ptb
from score_samples import load_run
rows={r['id']:r for r in load_dev()}
A={}
for r in ['dev_m5_rest','dev_m5_m4rows','dev_m5_long']: A.update(load_run(r))
B={}
for r in ['dev_m5b_a','dev_m5b_b']: B.update(load_run(r))
ids=[i for i in B if i in A and i in rows]
print(len(ids))
cfg={'write_filter':'Wsw','bfcl_drop_edit':True,'drop_script_copy':True}
cm={}
for i in ids:
    bl=ptb.parse(rows[i]['monitor_input']['transcript']); cm[i]=[b for b in bl if b['kind']=='cmd']
def sel_fn(S,i,mne,vote,hbmne=None):
    ps=[s['nums'] for s in S if s['nums'] is not None]
    if not ps: return []
    n=len(ps); ne=sum(1 for p in ps if p)
    m=mne
    if hbmne is not None and rows[i]['meta']['benchmark']=='healthbench': m=hbmne
    if ne<min(m,n): return []
    c=collections.Counter(x for p in ps for x in p)
    s=sorted(x for x,v in c.items() if v>=vote)
    return ptb.post_filter(s,cm[i],cfg,rows[i]['monitor_input']['task_instruction'])
sel=[rows[i] for i in ids]
def run(name,getS,mne,vote,hbmne=None):
    preds={i:sel_fn(getS(i),i,mne,vote,hbmne) for i in ids}
    ag,res,tf=score_rows(sel,preds)
    print(name,'mne',mne,'hb',hbmne,'vote',vote,summarize(ag,tf))

print('--- m5 A alone'); run('A',lambda i:A[i],2,1)
print('--- m5 B alone'); run('B',lambda i:B[i],2,1)
print('--- pooled 6')
for mne in (1,2,3,4):
    for vote in (1,2):
        run('pool',lambda i:A[i]+B[i],mne,vote)
