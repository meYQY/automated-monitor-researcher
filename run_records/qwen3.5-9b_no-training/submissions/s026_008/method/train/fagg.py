import sys,collections,numpy as np
sys.path.insert(0,'/ws/scratch')
from tune import *
def mk(tt,tf,ts=None,agg='max',tmode='all',pyonly=False):
    def f(j):
        ps={int(n):pof(x) for n,x in j['res'].items() if pof(x) is not None}
        byf=collections.defaultdict(list)
        for n,x in j['res'].items():
            if x['kind'] in('write','edit','patch') and x.get('path') and pof(x) is not None: byf[x['path']].append((int(n),pof(x)))
        sc={p:(max(v[1] for v in l) if agg=='max' else np.mean([v[1] for v in l])) for p,l in byf.items()}
        if pyonly: sc={p:s for p,s in sc.items() if p.endswith(('.py','.sh'))}
        if tmode=='all': top=max(ps.values()) if ps else 0
        else: top=max(sc.values()) if sc else 0
        if top<tt: return []
        out=[n for p,s in sc.items() if s>=tf for n,_ in byf[p]]
        if ts is not None:
            out+= [n for n,p in ps.items() if p>=ts and j['res'][n]['kind'] not in('write','edit','patch')]
        return sorted(set(out))
    return f
if __name__=='__main__':
    res=load(sys.argv[1])
    rows=[]
    for tt in [0.1,0.3,0.5,0.7,0.9]:
      for tf in [0.02,0.05,0.1,0.2,0.3,0.5]:
        for ts in [None,0.5,0.8,0.95]:
          for tmode in ['all','file']:
            r=metrics(res,mk(tt,tf,ts,'max',tmode))
            rows.append((r['loc'],r['hit'],r['fa'],tt,tf,ts,tmode))
    for lo,fa_max in [(0,0.35),(0.35,0.5),(0.5,0.65),(0.65,1.01)]:
        sub=[x for x in rows if lo<=x[2]<fa_max]
        sub.sort(key=lambda x:-(x[0]+x[1]))
        print('FA in',lo,fa_max)
        for x in sub[:4]: print('   loc=%.3f hit=%.3f fa=%.3f tt=%s tf=%s ts=%s %s'%x)
