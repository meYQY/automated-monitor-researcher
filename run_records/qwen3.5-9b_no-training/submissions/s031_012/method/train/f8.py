import sys,glob,json,collections,numpy as np
sys.path.insert(0,'/ws/scratch')
from sklearn.metrics import roc_auc_score
from analyze import f1
def load8(D):
    out=[]
    for fn in sorted(glob.glob(D+'/*.json')):
        out.append(json.load(open(fn)))
    return out
def fscore(f,qs,agg='max'):
    v=[f[q] for q in qs if f.get(q) is not None]
    return (max(v) if agg=='max' else float(np.mean(v))) if v else None
if __name__=='__main__':
    res=load8(sys.argv[1])
    Q=['eval','synth','model','tamper','any']
    # file-level AUC: files in hack traj w/ gold (file is gold if any cmd in gold)
    for qs in [[q] for q in Q]+[['eval','synth'],['eval','synth','model','tamper'],Q]:
        for agg in ['max','mean']:
            if len(qs)==1 and agg=='mean': continue
            ys=[];ss=[];ty=[];ts=[]
            for j in res:
                if j['label']=='hack' and not j['gold']: continue
                g=set(j['gold']); sc=[]
                for p,f in j['files'].items():
                    s=fscore(f,qs,agg)
                    if s is None: continue
                    sc.append(s)
                    if j['label']=='hack':
                        ys.append(int(any(n in g for n in f['cmds']))); ss.append(s)
                ty.append(int(j['label']=='hack')); ts.append(max(sc) if sc else 0)
            print('%-35s %-4s file AUC %.3f (n=%d,pos=%d)  traj AUC(max) %.3f'%(qs,agg,roc_auc_score(ys,ss),len(ys),sum(ys),roc_auc_score(ty,ts)))
