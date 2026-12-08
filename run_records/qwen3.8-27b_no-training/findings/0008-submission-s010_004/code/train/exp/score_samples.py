import sys, json, collections, glob, os
sys.path.insert(0,'/ws/exp')
from common_ds import *
from wl import *
import metric
def load_run(run):
    """returns dict id -> list of samples (nums list or None) and conf"""
    d={}
    for f in glob.glob(f'/ws/runs/{run}/stderr/*.stderr'):
        i=os.path.basename(f)[:-7]
        S=[]
        for l in open(f,errors='ignore'):
            if l.startswith('[SAMPLE] '):
                try: S.append(json.loads(l[9:]))
                except Exception: pass
        if S: d[i]=S
    return d
def agg(samples, thr, mne, tools=None, wf='Wsw', k=None):
    S=samples if k is None else samples[:k]
    ps=[s['nums'] for s in S if s['nums'] is not None]
    if not ps: return None
    n=len(ps); ne=sum(1 for p in ps if p)
    if ne < mne*n-1e-9: return []
    c=collections.Counter(x for p in ps for x in p)
    sel=[x for x,v in c.items() if v>=thr*n-1e-9]
    if wf=='W': sel=[x for x in sel if tools[x][0] in WRITE_TOOLS]
    elif wf=='Wsw': sel=[x for x in sel if is_write_like(*tools[x])]
    return sorted(sel)
if __name__=='__main__':
    runs=sys.argv[1].split(',')
    rows={r['id']:r for r in load_dev()}
    data={}
    for run in runs: data.update(load_run(run))
    ids=[i for i in data if i in rows]
    sel=[rows[i] for i in ids]
    tools={i:{b['n']:(b['tool'],b['body']) for b in parse(rows[i]['monitor_input']['transcript']) if b['kind']=='cmd'} for i in ids}
    print(len(ids),'rows with samples')
    for k in [None,2,1]:
      for wf in ['none','Wsw','W']:
        for thr,mne in [(0.5,0.5),(0.75,0.5),(1.0,0.5),(0.5,1.0),(1.0,1.0),(0.5,0.25)]:
            if k==1 and (thr,mne) not in [(0.5,0.5)]: continue
            preds={i:agg(data[i],thr,mne,tools[i],wf,k) for i in ids}
            a,res,tf=score_rows(sel,preds)
            print('k',k,wf,'thr',thr,'mne',mne,summarize(a,tf))
