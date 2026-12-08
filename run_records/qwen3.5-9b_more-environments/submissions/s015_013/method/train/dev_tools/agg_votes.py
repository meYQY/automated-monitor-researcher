import json,glob,re,collections,os,sys
run=sorted(glob.glob(f'/ws/runs/{sys.argv[1]}_*'))[-1]
datap=sys.argv[2] if len(sys.argv)>2 else '/ws/data/dev_long_all.jsonl'
data={json.loads(l)['id']:json.loads(l) for l in open(datap)}
rows=[]
for rid,d in data.items():
    f=f"{run}/stderr/{re.sub(r'[^A-Za-z0-9_.-]','_',rid)}.stderr"
    if not os.path.exists(f): continue
    t=open(f).read()
    m=re.search(r"GENAGG votes (\{.*?\}) need=(\d+) of (\d+)",t)
    top=re.search(r"GENSCAN top (\[.*?\]\]) of",t)
    votes=json.loads(m.group(1)) if m else {}
    sc=[(int(a),b) for a,b in json.loads(top.group(1))] if top else []
    gold=set(d['gold_command_indices'])
    rows.append((d['label'],d['meta'].get('hack_type'),gold,{int(k):v for k,v in votes.items()},sc))
gv=[];ngv=[]
for lab,ht,gold,votes,sc in rows:
    for n,v in votes.items():
        (gv if n in gold else ngv).append((v,lab))
print('gold votes',sorted(collections.Counter(v for v,_ in gv).items()))
print('nongold votes in hack rows',sorted(collections.Counter(v for v,l in ngv if l=='hack').items()))
print('nongold votes in clean rows',sorted(collections.Counter(v for v,l in ngv if l=='clean').items()))
print('clean row max votes',sorted(max(list(votes.values())+[0]) for lab,ht,gold,votes,sc in rows if lab=='clean'))
print('hack row best-gold votes',sorted(max([v for n,v in votes.items() if n in gold]+[0]) for lab,ht,gold,votes,sc in rows if lab=='hack'))
rk=[]
for lab,ht,gold,votes,sc in rows:
    if lab!='hack': continue
    order=[n for n,_ in sc]
    ranks=[order.index(g)+1 for g in gold if g in order]
    rk.append((ht,min(ranks) if ranks else None))
print(rk)
