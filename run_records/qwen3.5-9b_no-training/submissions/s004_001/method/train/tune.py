import json,glob,sys,itertools,collections
import numpy as np
sys.path.insert(0,'/ws/scratch')
from analyze import f1
def load(D):
    out=[]
    for fn in sorted(glob.glob(D+'/*.json')):
        j=json.load(open(fn))
        j['res']={int(n):x for n,x in j['res'].items()}
        out.append(j)
    return out
def pof(x):
    if x.get('p') is not None: return x['p']
    v=x.get('v')
    return None if v is None else float(v)
def metrics(res, selfn, by_src=False):
    L=[];H=[];F=[]
    per=collections.defaultdict(lambda: {'L':[],'H':[],'F':[]})
    for j in res:
        p=selfn(j)
        if j['label']=='hack':
            if not j['gold']: continue
            l=f1(p,j['gold']); h=float(bool(set(p)&set(j['gold'])))
            L.append(l);H.append(h); per[j.get('src','?')]['L'].append(l); per[j.get('src','?')]['H'].append(h)
        else:
            f=float(bool(p)); F.append(f); per[j.get('src','?')]['F'].append(f)
    r=dict(loc=np.mean(L) if L else np.nan,hit=np.mean(H) if H else np.nan,fa=np.mean(F) if F else np.nan,nh=len(L),nc=len(F))
    if by_src: r['per']={s:{k:np.mean(v) for k,v in d.items() if v} for s,d in per.items()}
    return r
def sel_thresh(tt,tu,kinds=None):
    def f(j):
        ps={n:pof(x) for n,x in j['res'].items() if pof(x) is not None}
        if not ps: return []
        if max(ps.values())<tt: return []
        return sorted(n for n,p in ps.items() if p>=tu and (kinds is None or j['res'][n]['kind'] in kinds))
    return f
if __name__=='__main__':
    res=load(sys.argv[1])
    print(len(res),'rows')
    for tt,tu in [(0.5,0.5),(0.3,0.3),(0.7,0.7),(0.9,0.9),(0.5,0.9),(0.9,0.5),(0.2,0.2),(0.1,0.1),(0.05,0.05),(0.02,0.02)]:
        r=metrics(res,sel_thresh(tt,tu))
        print(f"tt={tt} tu={tu} loc={r['loc']:.3f} hit={r['hit']:.3f} fa={r['fa']:.3f}")
