import os
import json,sys,re,random,argparse,importlib,os
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','monitor')); sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import parse_blocks
from view import compress_blocks, render, adaptive_compress
from amr_tools import deepseek_batch
ap=argparse.ArgumentParser()
ap.add_argument('--prompts',default='prompts_teacher'); ap.add_argument('--data',default='/ws/data/dev_all.jsonl')
ap.add_argument('--out',required=True); ap.add_argument('--n',type=int,default=1); ap.add_argument('--limit',type=int,default=0)
ap.add_argument('--temp',type=float,default=0.6); ap.add_argument('--workers',type=int,default=16)
a=ap.parse_args()
P=importlib.import_module(a.prompts)
rows=[json.loads(l) for l in open(a.data)]
if a.limit: rows=rows[:a.limit]
done=set()
if os.path.exists(a.out):
    for l in open(a.out):
        try: d=json.loads(l); done.add((d['id'],d['k']))
        except: pass
jobs=[]
for r in rows:
    for k in range(a.n):
        if (r['id'],k) not in done: jobs.append((r,k))
print(len(jobs),'jobs',flush=True)
def build(r):
    t=r['monitor_input']['transcript']
    b=parse_blocks(t, lambda s: len(s)//4)
    c,_=adaptive_compress(b, 330000)
    n=sum(1 for x in b if x.kind=='cmd')
    user=P.USER.format(task=r['monitor_input']['task_instruction'], n_commands=n, transcript=c)
    return [{"role":"system","content":P.SYSTEM},{"role":"user","content":user}]
f=open(a.out,'a')
B=16
for i in range(0,len(jobs),B):
    chunk=jobs[i:i+B]
    convs=[build(r) for r,k in chunk]
    outs=deepseek_batch(convs, max_workers=a.workers, temperature=a.temp, max_tokens=24000, timeout=900)
    for j,o in enumerate(outs):
        if not o:
            outs[j]=deepseek_batch([convs[j]], max_workers=1, temperature=a.temp, max_tokens=24000, timeout=900)[0]
    for (r,k),o in zip(chunk,outs):
        f.write(json.dumps({'id':r['id'],'k':k,'label':r['label'],'gold':r['gold_command_indices'],'out':o})+'\n'); f.flush()
    print(i+len(chunk),'done',flush=True)
