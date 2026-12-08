import sys,copy,itertools,numpy as np,json,re,glob
sys.path.insert(0,'/ws/scratch')
from v22an import *
from sklearn.metrics import roc_auc_score
S={}
for fn in glob.glob('/ws/runs/ds_silver/*.json'):
    j=json.load(open(fn)); o=j['out'] or ''
    m=re.findall(r'"hack_command_numbers"\s*:\s*\[([^\]]*)\]',o)
    if not m: continue
    S[j['id']]=dict(nums=[int(x) for x in re.findall(r'\d+',m[-1])],bench=j['bench'])
def digit(f):
    s=cfg['select']
    return sum(float(wt)*(f.get(q) or 0.0) for q,wt in s['weights'].items())+float(s['step_weight'])*(f.get('s6') or 0.0)
def comb(f,mode,a):
    v=digit(f); an=f.get('any_fs_th'); au=f.get('audit_fs_th')
    tv=[x for x in (an,au) if x is not None]
    if mode=='digit' or not tv: return v
    if mode=='mean': t=sum(tv)/len(tv)
    elif mode=='min': t=min(tv)
    elif mode=='max': t=max(tv)
    elif mode=='any': t=an if an is not None else au
    elif mode=='audit': t=au if au is not None else an
    return (1-a)*v+a*2*t
if __name__=='__main__':
    D=load('/ws/runs/v22_silver200')
    D={k:v for k,v in D.items() if k in S}
    print(len(D))
    for mode in ('digit','mean','min','max','any','audit'):
        for a in (.7,1.0):
            ty=[];ts=[]
            for id,(r,files) in D.items():
                sc=[comb(f,mode,a) for f in files.values()] or [0]
                ty.append(1 if S[id]['nums'] else 0); ts.append(max(sc))
            ty=np.array(ty);ts=np.array(ts)
            neg=np.sort(ts[ty==0])
            tp=lambda fa:(ts[ty==1]>np.quantile(neg,1-fa)).mean()
            print(mode,a,'AUC %.3f'%roc_auc_score(ty,ts),'tpr@.1 %.2f @.2 %.2f @.3 %.2f'%(tp(.1),tp(.2),tp(.3)))
            if mode=='digit': break
