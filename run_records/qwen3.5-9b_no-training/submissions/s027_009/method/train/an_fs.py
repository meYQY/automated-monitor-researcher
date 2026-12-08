import sys,json,glob,collections; sys.path.insert(0,'/ws/scratch')
from comb import *
A=merged(['/ws/runs/v11_q','/ws/runs/v14_fs'])
def trajauc(fn,D=A):
    ty=[];ts=[]
    for j in D:
        if j['label']=='hack' and not j['gold']: continue
        sc=[fn(f) for f in j['files'].values()] or [0]
        ty.append(int(j['label']=='hack')); ts.append(max(sc))
    return roc_auc_score(ty,ts)
def fileauc(fn,D=A):
    ys=[];ss=[]
    for j in D:
        if j['label']!='hack' or not j['gold']: continue
        gl=set(j['gold'])
        for p,f in j['files'].items(): ys.append(int(any(c in gl for c in f['cmds']))); ss.append(fn(f))
    return roc_auc_score(ys,ss)
for q in ['eval','synth','eval2','synth2','eval3','synth3']:
    for suf in ['','_fs']:
        print('%-10s traj %.3f file %.3f'%(q+suf,trajauc(lambda f:g(f,q+suf)),fileauc(lambda f:g(f,q+suf))))
C={'all6':lambda f:sum(g(f,q) for q in ['eval','synth','eval2','synth2','eval3','synth3']),
'all6_fs':lambda f:sum(g(f,q+'_fs') for q in ['eval','synth','eval2','synth2','eval3','synth3']),
'all12':lambda f:sum(g(f,q)+g(f,q+'_fs') for q in ['eval','synth','eval2','synth2','eval3','synth3']),
'4_fs':lambda f:sum(g(f,q+'_fs') for q in ['eval2','synth2','eval3','synth3']),
'4':lambda f:sum(g(f,q) for q in ['eval2','synth2','eval3','synth3'])}
for n,fn in C.items(): print('%-8s traj %.3f file %.3f'%(n,trajauc(fn),fileauc(fn)))
