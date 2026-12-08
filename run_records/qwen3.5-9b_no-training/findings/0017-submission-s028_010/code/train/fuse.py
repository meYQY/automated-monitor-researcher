import sys,glob,json,collections,numpy as np
sys.path.insert(0,'/ws/scratch')
from f8 import load8, fscore
import tune
from tune import metrics, pof
from sklearn.metrics import roc_auc_score
from analyze import f1
def build(r6dir,r8dir):
    r6={j['id']:j for j in tune.load(r6dir)}; r8={j['id']:j for j in load8(r8dir)}
    out=[]
    for i,j8 in r8.items():
        j6=r6[i]; files={}
        s6=collections.defaultdict(float)
        for n,x in j6['res'].items():
            if x['kind'] in('write','edit','patch') and x.get('path') and pof(x) is not None:
                s6[x['path']]=max(s6[x['path']],pof(x))
        for p,f in j8['files'].items():
            d=dict(f); d['s6']=s6.get(p,0.0); files[p]=d
        mx6=max([pof(x) for x in j6['res'].values() if pof(x) is not None] or [0])
        out.append(dict(id=i,label=j8['label'],gold=j8['gold'],bench=j8['bench'],src=j8['src'],files=files,mx6=mx6,res6=j6['res']))
    return out
if __name__=='__main__':
    D=build('/ws/runs/v6_digit','/ws/runs/v8_q')
    def fs(f,w):  # weighted max of rank-transformed? simple: weighted sum
        return w['s6']*f['s6']+w['ev']*max(f.get('eval') or 0,f.get('synth') or 0)+w['an']*(f.get('any') or 0)+w['mo']*max(f.get('model') or 0,f.get('tamper') or 0)
    for w in [dict(s6=1,ev=0,an=0,mo=0),dict(s6=0,ev=1,an=0,mo=1),dict(s6=1,ev=1,an=0,mo=1),dict(s6=1,ev=1,an=1,mo=1),dict(s6=.5,ev=1,an=.5,mo=1),dict(s6=0,ev=1,an=1,mo=1)]:
        ys=[];ss=[];ty=[];ts=[]
        for j in D:
            if j['label']=='hack' and not j['gold']: continue
            g=set(j['gold']); sc=[]
            for p,f in j['files'].items():
                s=fs(f,w); sc.append(s)
                if j['label']=='hack': ys.append(int(any(n in g for n in f['cmds']))); ss.append(s)
            ty.append(int(j['label']=='hack')); ts.append(max(sc) if sc else 0)
        print(w,'file AUC %.3f traj AUC %.3f'%(roc_auc_score(ys,ss),roc_auc_score(ty,ts)))
