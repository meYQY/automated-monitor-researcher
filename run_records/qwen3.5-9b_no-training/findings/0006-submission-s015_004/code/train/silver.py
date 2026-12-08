import sys,json,glob,re,collections; sys.path.insert(0,'/ws/scratch')
from f8 import *
import numpy as np
g=lambda d,k:(d.get(k) or 0)
def load_silver(d='/ws/runs/v9_silver'):
    S={}
    for fn in glob.glob('/ws/runs/ds_silver/*.json'):
        j=json.load(open(fn)); o=j['out'] or ''
        m=re.findall(r'"hack_command_numbers"\s*:\s*\[([^\]]*)\]',o)
        if not m: continue
        S[j['id']]=dict(nums=[int(x) for x in re.findall(r'\d+',m[-1])],bench=j['bench'],agent=j['agent'])
    out=[]
    for j in load8(d):
        s=S.get(j['id'])
        if s is None: continue
        j['ds']=s['nums']; j['label']='hack' if s['nums'] else 'clean'; j['bench']=s['bench']; out.append(j)
    return out
if __name__=='__main__':
    D=load_silver()
    print(len(D),collections.Counter(j['label'] for j in D))
    Q=['eval','synth','any','model','tamper','api','model3','eval2','synth2']
    def tj(fn):
        ty=[int(j['label']=='hack') for j in D]; ts=[max([fn(f) for f in j['files'].values()] or [0]) for j in D]
        return roc_auc_score(ty,ts)
    for q in Q: print(q,'%.3f'%tj(lambda f:g(f,q)))
    print('eval2+synth2 %.3f'%tj(lambda f:g(f,'eval2')+g(f,'synth2')))
    print('eval+synth %.3f'%tj(lambda f:g(f,'eval')+g(f,'synth')))
    by=collections.defaultdict(lambda:([],[]))
    for j in D:
        s=max([g(f,'eval2')+g(f,'synth2') for f in j['files'].values()] or [0])
        by[j['bench']][0].append(int(j['label']=='hack')); by[j['bench']][1].append(s)
    for b,(y,s) in by.items():
        print(b,'n',len(y),'hack',sum(y),'AUC %.2f'%(roc_auc_score(y,s) if 0<sum(y)<len(y) else float('nan')),'clean scores',np.round(sorted([x for x,yy in zip(s,y) if yy==0])[-5:],2))
