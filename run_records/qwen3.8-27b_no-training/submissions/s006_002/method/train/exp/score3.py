import sys, json, collections
sys.path.insert(0,'/ws/exp')
from score2 import *
from post import *
def votes_for(name, rows):
    outs=load_preds(name,rows)
    return outs
def aggregate(outs, rows, thr_frac, min_nonempty_frac, tools, wfilter='Wsw'):
    preds={}
    for r in rows:
        ps=[p for p in outs.get(r['id'],[]) if p is not None]
        if not ps: preds[r['id']]=None; continue
        k=len(ps); ne=sum(1 for p in ps if p)
        if ne < min_nonempty_frac*k - 1e-9: preds[r['id']]=[]; continue
        c=collections.Counter(n for p in ps for n in p)
        sel=[n for n,v in c.items() if v>=thr_frac*k-1e-9]
        if wfilter=='W': sel=[n for n in sel if tools[r['id']][n][0] in WRITE_TOOLS]
        elif wfilter=='Wsw': sel=[n for n in sel if is_write_like(*tools[r['id']][n])]
        preds[r['id']]=sorted(sel)
    return preds
if __name__=='__main__':
    name=sys.argv[1]
    rows=[r for r in load_dev() if r['label']!='unverified']
    tools={r['id']:{b['n']:(b['tool'],b['body']) for b in parse(r['monitor_input']['transcript']) if b['kind']=='cmd'} for r in rows}
    outs=votes_for(name,rows)
    for wf in ['none','Wsw','W']:
      for thr in [0.34,0.5,0.67,1.0]:
        for mne in [0.34,0.5,0.67]:
            preds=aggregate(outs,rows,thr,mne,tools,wf)
            agg,res,tf=score_rows(rows,preds)
            print(wf,'thr',thr,'min_ne',mne,summarize(agg,tf))
