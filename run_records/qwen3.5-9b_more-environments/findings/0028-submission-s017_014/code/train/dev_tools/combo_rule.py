import json,glob,re,os,sys,itertools
def load(runname, datap):
    run=sorted(glob.glob(f'/ws/runs/{runname}_*'))[-1]
    data={json.loads(l)['id']:json.loads(l) for l in open(datap)}
    rows=[]
    for l in open(run+'/preds.jsonl'):
        r=json.loads(l); d=data[r['id']]
        f=f"{run}/stderr/{re.sub(r'[^A-Za-z0-9_.-]','_',r['id'])}.stderr"
        t=open(f).read() if os.path.exists(f) else ''
        m=re.search(r"GENAGG votes (\{.*?\}) need=(\d+) of (\d+)",t)
        votes={int(k):v for k,v in json.loads(m.group(1)).items()} if m else {}
        nv=int(m.group(3)) if m else 5
        ms=re.search(r"GENSCAN top (\[\[.*?\]\]) of (\d+)",t)
        top={int(a):b for a,b in json.loads(ms.group(1))} if ms else {}
        rows.append(dict(lab=d['label'],gold=set(d['gold_command_indices']),votes=votes,nv=nv,top=top,pred=set(r['pred']),id=r['id']))
    return rows
if __name__=='__main__':
    rows=load('m16long','/ws/data/dev_long_all.jsonl')+load('m16lc2','/ws/data/dev_longclean2.jsonl')
    def ev(rule):
        H=[];F=[]
        for r in rows:
            sel=set(n for n,v in r['votes'].items() if rule(n,v,r['top'].get(n,0),r['nv']))
            if r['lab']=='hack':
                g=r['gold']; tp=len(g&sel); pr=tp/len(sel) if sel else 0; rc=tp/len(g); f=2*pr*rc/(pr+rc) if pr+rc else 0
                H.append((tp>0,f))
            else: F.append(bool(sel))
        return sum(h for h,_ in H),len(H),round(sum(f for _,f in H)/max(1,len(H)),3),sum(F),len(F)
    for name,rule in [('v>=4',lambda n,v,s,nv:v>=4),('v>=3',lambda n,v,s,nv:v>=3),('v>=2',lambda n,v,s,nv:v>=2),
        ('v>=4|v>=2&s>=.8',lambda n,v,s,nv:v>=4 or (v>=2 and s>=.8)),
        ('v>=4|v>=3&s>=.7',lambda n,v,s,nv:v>=4 or (v>=3 and s>=.7)),
        ('v>=3|v>=1&s>=.9',lambda n,v,s,nv:v>=3 or (v>=1 and s>=.9)),
        ('v>=4|v>=1&s>=.93',lambda n,v,s,nv:v>=4 or (v>=1 and s>=.93)),
        ('v>=1&s>=.85',lambda n,v,s,nv:v>=1 and s>=.85),
        ]:
        print(name,ev(rule))
