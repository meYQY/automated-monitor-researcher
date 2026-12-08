import sys; sys.path.insert(0,'/ws/work/cal')
from feat import *
import metric
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
NAMES=['v4s1','v4s2','v4s3','v4s4','v4s5','v4s6']
rows=[r for r in load(['a','f'])]
D=[]  # per (row, subset)
for r in rows:
    if r['label']=='hack' and not r['gold_command_indices']: continue
    tr=r['monitor_input']['transcript']; tab=cmd_table(tr); ncmd=r['monitor_input']['command_count']
    valid=set(range(1,ncmd+1)); S=load_samples(r['id'],NAMES,valid)
    if len(S)<6: print('skip',r['id'],len(S)); continue
    for sub in itertools.combinations(range(6),4):
        feats,votes,flagged=rowfeats(tab,[S[i] for i in sub],ncmd)
        D.append(dict(id=r['id'],label=r['label'],gold=set(r['gold_command_indices'] or []),feats=feats,votes=votes,flagged=flagged,sub=sub,tab=tab,ncmd=ncmd))
print(len(D))
import pickle; pickle.dump(D,open('/ws/work/cal/D.pkl','wb'))
