import sys,json,glob,os,collections
sys.path.insert(0,'/ws/exp'); sys.path.insert(0,'/ws/methods/m17/monitor')
from common_ds import *
from score_samples import load_run
import ptb
rows={r['id']:r for r in load_dev()}
runsets=[['dev_m5_m4rows','dev_m5_rest'],['dev_m5b_a','dev_m5b_b']]
cmdcache={}
def cmds(i):
    if i not in cmdcache: cmdcache[i]=[b for b in ptb.parse(rows[i]['monitor_input']['transcript']) if b['kind']=='cmd']
    return cmdcache[i]
def agg(S,i,mne,vote,fallback=True):
    ps=[s['nums'] for s in S if s['nums'] is not None]
    if not ps: return []
    ne=sum(1 for p in ps if p)
    if ne<mne: return []
    c=collections.Counter(x for p in ps for x in set(p))
    sel=sorted(c)
    cfg=dict(write_filter='Wsw',drop_script_copy=True,bfcl_drop_edit=True)
    task=rows[i]['monitor_input']['task_instruction']
    if vote>1:
        sel2=[x for x in sel if c[x]>=vote]
        if sel2 or not fallback: sel=sel2
    return ptb.post_filter(sel,cmds(i),cfg,task)
for rs in runsets:
    data={}
    for run in rs:
        data.update(load_run(run))
    ids=[i for i in data if i in rows]
    sel=[rows[i] for i in ids]
    print(rs,len(ids))
    for mne in [1,2]:
        for vote in [1,2,3]:
            preds={i:agg(data[i],i,mne,vote) for i in ids}
            a,res,tf=score_rows(sel,preds); print('mne',mne,'vote',vote,summarize(a,tf))
