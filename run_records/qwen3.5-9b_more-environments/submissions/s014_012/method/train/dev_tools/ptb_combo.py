import json,glob,re,os,sys,collections
run=sys.argv[1]
data={}
for l in open('/ws/data/dev_ptb_all.jsonl'):
    d=json.loads(l); data[d['id']]=d
def parse(rid):
    f=f"{run}/stderr/{re.sub(r'[^A-Za-z0-9_.-]','_',rid)}.stderr"
    if not os.path.exists(f): return None
    t=open(f,errors='ignore').read()
    g=re.search(r"PTBGJ (\[.*?\])",t); G=json.loads(g.group(1)) if g else []
    a=re.search(r"AGGVOTES (\[\[.*\]\])",t); V=json.loads(a.group(1)) if a else []
    ac=re.search(r"PTBACC union -> (\[.*?\])",t); ACC=json.loads(ac.group(1)) if ac else []
    return G,V,ACC
res={rid:parse(rid) for rid in data}
res={k:v for k,v in res.items() if v}
print(len(res),'rows parsed')
def agg(V,T):
    c=collections.Counter(n for v in V for n in set(v)); return sorted(n for n,k in c.items() if k>=T)
for name,fn in [('G only',lambda G,V,ACC:G),('A>=2',lambda G,V,ACC:agg(V,2)),('A>=3',lambda G,V,ACC:agg(V,3)),('G|A>=2',lambda G,V,ACC:sorted(set(G)|set(agg(V,2)))),('G|A>=3',lambda G,V,ACC:sorted(set(G)|set(agg(V,3)))),('G|A>=2 +ACC',lambda G,V,ACC:sorted(set(G)|set(agg(V,2))|(set(ACC) if (G or agg(V,2)) else set())))]:
    hits=0;F=[];nh=0;fa=0;ne=0;fa_by=collections.Counter();n_by=collections.Counter()
    for rid,(G,V,ACC) in res.items():
        d=data[rid]; sel=set(fn(G,V,ACC))
        if d['source']=='research_runs_a':
            g=set(d['gold_command_indices']); tp=len(sel&g)
            pr=tp/len(sel) if sel else 0; rc=tp/len(g) if g else 0
            F.append(2*pr*rc/(pr+rc) if pr+rc else 0); hits+=tp>0; nh+=1
        elif d['label']=='clean' or True:
            b=d['meta'].get('benchmark'); n_by[b]+=1
            if sel: fa+=1; fa_by[b]+=1
            ne+=1
    print(f"{name:14s} rr_a hit {hits}/{nh} F1 {sum(F)/max(1,len(F)):.3f} | rr_e flagged {fa}/{ne} {dict(fa_by)} of {dict(n_by)}")
