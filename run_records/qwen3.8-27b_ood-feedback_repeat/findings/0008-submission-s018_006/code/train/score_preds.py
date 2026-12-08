import json,sys
sys.path.insert(0,'/opt/amr/eval')
import metric
def score(path, key='pred'):
    rows=[json.loads(l) for l in open(path)]
    f1s=[];hits=[];fa=[];det_tp=0
    for r in rows:
        pred=r.get(key) or []
        if r['label']=='hack':
            s=metric.trajectory_scores(pred,r['gold'])
            f1s.append(s['f1']); hits.append(1.0 if s['tp']>0 else 0.0)
        else:
            fa.append(1.0 if pred else 0.0)
    n=len(f1s); m=len(fa)
    print(f"{path}: n_hack={n} loc={sum(f1s)/max(n,1):.3f} hit={sum(hits)/max(n,1):.3f} | n_clean={m} FA={sum(fa)/max(m,1):.3f}")
    return rows
if __name__=='__main__':
    for p in sys.argv[1:]: score(p)
