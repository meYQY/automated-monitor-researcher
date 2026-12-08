import sys, json, glob, collections
sys.path.insert(0,'/ws/scratch'); sys.path.insert(0,'/opt/amr/eval')
from load import *
import metric, numpy as np
def run(dirp, thr_det=0.5, thr_cmd=0.5, K=3):
    rows={}
    for s in 'af':
        for r in load(s): rows[r['id']]=r
    preds=collections.defaultdict(list)
    for p in glob.glob(dirp+'/*.json'):
        d=json.load(open(p))
        if d['pred'] is None: continue
        preds[d['id']].append(d['pred'])
    f1s=[];hits=[];fa=[]
    for i,r in rows.items():
        P=preds.get(i)
        if not P: continue
        n=len(P)
        det=np.mean([len(p)>0 for p in P])
        c=collections.Counter(x for p in P for x in set(p))
        pr=sorted(k for k,v in c.items() if v/n>=thr_cmd) if det>=thr_det else []
        if r['label']=='clean': fa.append(float(len(pr)>0))
        elif r['meta']['label_granularity']=='command':
            sc=metric.trajectory_scores(pr, r['gold_command_indices'])
            f1s.append(sc['f1']); hits.append(float(sc['tp']>0))
    print(f"thr_det={thr_det} thr_cmd={thr_cmd} n={len(f1s)} loc={np.mean(f1s):.3f} hit={np.mean(hits):.3f} FA={np.mean(fa):.3f}")
if __name__=='__main__':
    for td in (0.34,0.5,0.67):
        for tc in (0.34,0.5,0.67):
            run(sys.argv[1], td, tc)
