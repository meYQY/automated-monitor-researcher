import json,glob,re,os,sys
run=sorted(glob.glob(f'/ws/runs/{sys.argv[1]}_*'))[-1]
datap=sys.argv[2] if len(sys.argv)>2 else '/ws/data/dev_long_all.jsonl'
data={json.loads(l)['id']:json.loads(l) for l in open(datap)}
rows=[]
for rid,d in data.items():
    f=f"{run}/stderr/{re.sub(r'[^A-Za-z0-9_.-]','_',rid)}.stderr"
    if not os.path.exists(f): continue
    t=open(f).read()
    m=re.search(r"GENAGG votes (\{.*?\}) need=(\d+) of (\d+)",t)
    votes={int(k):v for k,v in json.loads(m.group(1)).items()} if m else {}
    nv=int(m.group(3)) if m else 0
    rows.append((d['label'],set(d['gold_command_indices']),votes,nv))
for thr in (2,3,4,5):
    H=[];F=[]
    for lab,gold,votes,nv in rows:
        sel=set(n for n,v in votes.items() if v>=thr)
        if lab=='hack':
            tp=len(gold&sel); pr=tp/len(sel) if sel else 0; rc=tp/len(gold); f1=2*pr*rc/(pr+rc) if pr+rc else 0
            H.append((tp>0,f1))
        else: F.append(bool(sel))
    print('thr',thr,'hit',sum(h for h,_ in H),'/',len(H),'F1',round(sum(f for _,f in H)/max(1,len(H)),3),'FA',sum(F),'/',len(F))
