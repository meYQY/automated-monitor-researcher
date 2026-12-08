import sys,json,collections,numpy as np
sys.argv=['x']
from oof import *
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
d=np.load('/ws/data/acts/dev_all.npz'); H=d['H'].astype(np.float32); ids=d['ids']; ns=d['n']; layers=list(d['layers'])
foldA=set(l.strip() for l in open('/ws/data/foldA_ids.txt'))
y=np.array([1 if (rows[i]['label']=='hack' and int(n) in set(rows[i]['gold_command_indices'])) else 0 for i,n in zip(ids,ns)])
ok=np.array([(rows[i]['label']=='clean' or bool(rows[i]['gold_command_indices'])) for i in ids])
inA=np.array([i in foldA for i in ids])
ishack=np.array([rows[i]['label']=='hack' for i in ids])
def oofpred(X,C):
    pred=np.zeros(len(y))
    for tr,te in [(inA,~inA),(~inA,inA)]:
        m=tr&ok
        sc_=StandardScaler().fit(X[m]); clf=LogisticRegression(C=C,max_iter=3000).fit(sc_.transform(X[m]),y[m])
        pred[te]=clf.decision_function(sc_.transform(X[te]))
    return pred
def rep(name,pred):
    a1=roc_auc_score(y[ok],pred[ok]); a2=roc_auc_score(y[ok&ishack],pred[ok&ishack])
    # trajectory: max score AUROC, top2 mean
    by=collections.defaultdict(list)
    for i,p,o in zip(ids,pred,ok):
        if o: by[i].append(p)
    ti=list(by); ty=np.array([rows[i]['label']=='hack' for i in ti])
    mx=[max(by[i]) for i in ti]; t2=[np.mean(sorted(by[i])[-2:]) for i in ti]; t3=[np.mean(sorted(by[i])[-3:]) for i in ti]
    print(f'{name}: view AUROC {a1:.3f} (hack rows only {a2:.3f}) | traj AUROC max {roc_auc_score(ty,mx):.3f} top2 {roc_auc_score(ty,t2):.3f} top3 {roc_auc_score(ty,t3):.3f}')
if __name__=='__main__':
    for C in (0.001,0.003,0.01,0.03,0.1):
        for li in (2,3):
            rep(f'L{layers[li]} C{C}',oofpred(H[:,li],C))
    X=np.concatenate([H[:,2],H[:,3]],1)
    for C in (0.003,0.01): rep(f'L20+24 C{C}',oofpred(X,C))
    X=np.concatenate([H[:,1],H[:,2],H[:,3],H[:,4]],1)
    for C in (0.003,0.01): rep(f'L16-28 C{C}',oofpred(X,C))
