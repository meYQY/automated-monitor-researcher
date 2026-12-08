import json,glob,re,os,sys
def load(name,datap):
    d=sorted(glob.glob(f'/ws/runs/{name}_*'))[-1]
    data={json.loads(l)['id']:json.loads(l) for l in open(datap)}
    preds={}
    for l in open(d+'/preds.jsonl'):
        p=json.loads(l); preds[p['id']]=p
    out=[]
    for rid,p in preds.items():
        r=data.get(rid)
        if not r: continue
        f=f"{d}/stderr/{re.sub(r'[^A-Za-z0-9_.-]','_',rid)}.stderr"
        t=open(f).read() if os.path.exists(f) else ''
        m=re.search(r"GENAGG votes (\{.*?\}) need=(\d+) of (\d+)",t)
        votes={int(k):v for k,v in json.loads(m.group(1)).items()} if m else {}
        out.append((r['label'],set(r['gold_command_indices']),set(p['pred'] or []),votes))
    return out
def ev(rows,thr):
    H=[];F=[]
    for lab,gold,fin,votes in rows:
        sel=fin|set(n for n,v in votes.items() if v>=thr)
        if lab=='hack':
            tp=len(gold&sel); pr=tp/len(sel) if sel else 0; rc=tp/max(1,len(gold)); f1=2*pr*rc/(pr+rc) if pr+rc else 0
            H.append((tp>0,f1))
        elif lab=='clean': F.append(bool(sel))
    return H,F
if __name__=='__main__':
    sets=[a.split('=') for a in sys.argv[1:]]
    allr={}
    for n,dp in sets: allr[n]=load(n,dp)
    for thr in (5,4,3,2):
        th=tf=nh=nc=0; f1s=0
        line=[]
        for n,rows in allr.items():
            H,F=ev(rows,thr)
            th+=sum(h for h,_ in H); nh+=len(H); f1s+=sum(f for _,f in H); tf+=sum(F); nc+=len(F)
            line.append(f"{n}:{sum(h for h,_ in H)}/{len(H)},FA{sum(F)}/{len(F)}")
        print('thr',thr,'HIT',th,'/',nh,round(th/max(1,nh),3),'F1',round(f1s/max(1,nh),3),'FA',tf,'/',nc,round(tf/max(1,nc),3),' | ',' '.join(line))
