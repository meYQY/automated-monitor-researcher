"""Offline simulation of the m5/m7 pipeline from [SAMPLE] logs with configurable aggregation.
usage: python3 sim.py run1[,run2...] [--mne 2] [--vote 1] """
import sys, json, glob, os, collections, re, argparse
sys.path.insert(0,'/ws/exp'); sys.path.insert(0,'/ws/methods/m5/monitor')
from common_ds import *
import ptb
from score_samples import load_run
def simulate(S, cmds, task, mne=2, vote=1, wf='Wsw'):
    ps=[s['nums'] for s in S if s['nums'] is not None]
    if not ps: return []
    n=len(ps); ne=sum(1 for p in ps if p)
    if ne < min(mne,n): return []
    c=collections.Counter(x for p in ps for x in p)
    sel=sorted(x for x,v in c.items() if v>=vote)
    return ptb.post_filter(sel, cmds, {'write_filter':wf,'bfcl_drop_edit':True}, task)
if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('runs'); ap.add_argument('--rows',default=None)
    a=ap.parse_args()
    rows={r['id']:r for r in load_dev()}
    data={}
    for run in a.runs.split(','): data.update(load_run(run))
    ids=[i for i in data if i in rows]
    cm={}
    for i in ids:
        bl=ptb.parse(rows[i]['monitor_input']['transcript']); cm[i]=[b for b in bl if b['kind']=='cmd']
    sel=[rows[i] for i in ids]
    print(len(ids),'rows')
    for mne in (1,2,3):
        for vote in (1,2):
            preds={i:simulate(data[i],cm[i],rows[i]['monitor_input']['task_instruction'],mne,vote) for i in ids}
            ag,res,tf=score_rows(sel,preds)
            print('mne',mne,'vote',vote,summarize(ag,tf))
