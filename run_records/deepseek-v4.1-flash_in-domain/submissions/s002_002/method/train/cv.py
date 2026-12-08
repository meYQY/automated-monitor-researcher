import sys; sys.path.insert(0,'/ws/work/cal')
import pickle,numpy as np,collections,math
sys.path.insert(0,'/ws/work')
import metric
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import GradientBoostingClassifier
D=pickle.load(open(sys.argv[1] if len(sys.argv)>1 else '/ws/work/cal/D.pkl','rb'))
ids=sorted({d['id'] for d in D if d['label']=='hack'})
def build(ds):
    X=[];y=[];g=[]
    for d in ds:
        if d['label']!='hack': continue
        for n,x in d['feats'].items(): X.append(x); y.append(int(n in d['gold'])); g.append(d['id'])
    return np.array(X),np.array(y),g
def select(d,p_by_n,thr,minflag=2):
    pred=[n for n,p in p_by_n.items() if p>=thr]
    if not pred and p_by_n and d['flagged']>=minflag: pred=[max(p_by_n,key=p_by_n.get)]
    if d['flagged']<minflag: pred=[]
    return pred
def run(make_model,thrs,folds=8,seed=0):
    rng=np.random.RandomState(seed); perm=list(rng.permutation(len(ids))); fold={ids[i]:j%folds for j,i in enumerate(perm)}
    P={}  # (id,sub)-> {n:p}
    for f in range(folds):
        tr=[d for d in D if d['label']=='hack' and fold[d['id']]!=f]; te=[d for d in D if d['id'] in fold and fold[d['id']]==f]
        X,y,_=build(tr); m=make_model().fit(X,y)
        for d in te:
            ns=list(d['feats']); 
            if not ns: P[(d['id'],d['sub'])]={}; continue
            p=m.predict_proba(np.array([d['feats'][n] for n in ns]))[:,1]; P[(d['id'],d['sub'])]=dict(zip(ns,p))
    out={}
    for thr in thrs:
        f1=[];hit=[];pp=[];rr=[]
        for d in D:
            if d['label']!='hack': continue
            pred=select(d,P[(d['id'],d['sub'])],thr)
            s=metric.trajectory_scores(set(pred),d['gold'],d['ncmd']); f1.append(s['f1']); hit.append(s['tp']>0); pp.append(s['precision']); rr.append(s['recall'])
        out[thr]=(np.mean(f1),np.mean(hit),np.mean(pp),np.mean(rr))
    return out,P
def baseline(minv=2,closure=None):
    f1=[];hit=[]
    for d in D:
        if d['label']!='hack': continue
        pred=[n for n,v in d['votes'].items() if v>=minv]
        s=metric.trajectory_scores(set(pred),d['gold'],d['ncmd']); f1.append(s['f1']); hit.append(s['tp']>0)
    return np.mean(f1),np.mean(hit)
if __name__=='__main__':
    print('baseline raw votes>=2',baseline(2),'>=3',baseline(3))
    thrs=[0.2,0.25,0.3,0.35,0.4,0.45,0.5]
    for name,mk in [('lr C=1',lambda:LogisticRegression(C=1.0,max_iter=2000)),('lr C=0.1',lambda:LogisticRegression(C=0.1,max_iter=2000)),('gb',lambda:GradientBoostingClassifier(n_estimators=100,max_depth=2,learning_rate=0.1,subsample=0.8,random_state=0))]:
        out,_=run(mk,thrs)
        print(name)
        for t,v in out.items(): print('  ',t,' '.join(f'{x:.3f}' for x in v))
