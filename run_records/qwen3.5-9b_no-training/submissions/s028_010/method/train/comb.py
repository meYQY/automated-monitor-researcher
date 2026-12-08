import sys,json,glob,collections; sys.path.insert(0,'/ws/scratch')
from f8 import *
from tune import metrics
import numpy as np
g=lambda d,k:(d.get(k) or 0)
def merged(dirs):
    ds=[{j['id']:j for j in load8(d)} for d in dirs]
    out=[]
    for i,j in ds[0].items():
        j=json.loads(json.dumps(j))
        for d in ds[1:]:
            if i in d:
                for p,f in d[i]['files'].items():
                    if p in j['files']: j['files'][p].update({k:v for k,v in f.items() if k not in('cmds','kinds')})
        out.append(j)
    return out
def fscore2(f,w):
    return max(g(f,'eval2'),g(f,'synth2'),g(f,'eval')*w.get('v1',0),g(f,'synth')*w.get('v1',0))+w.get('any',0)*g(f,'any')
if __name__=='__main__':
    D=merged(['/ws/runs/v8_q','/ws/runs/v9_q'])
    def trajauc(fn):
        ty=[];ts=[]
        for j in D:
            if j['label']=='hack' and not j['gold']: continue
            sc=sorted([fn(f) for f in j['files'].values()],reverse=True) or [0]
            ty.append(int(j['label']=='hack')); ts.append(sc)
        return ty,ts
    fn=lambda f:fscore2(f,dict(v1=1,any=.5))
    ty,ts=trajauc(fn)
    for name,fx in [('top1',lambda s:s[0]),('top2',lambda s:s[1] if len(s)>1 else 0),('top1+top2',lambda s:s[0]+(s[1] if len(s)>1 else 0)),('sum',lambda s:sum(s)),('top1+.5top2',lambda s:s[0]+.5*(s[1] if len(s)>1 else 0)),('n>.3',lambda s:sum(x>.3 for x in s)),('n>.5',lambda s:sum(x>.5 for x in s)),('top1+top2+top3',lambda s:sum(s[:3]))]:
        print(name,'%.3f'%roc_auc_score(ty,[fx(s) for s in ts]))
