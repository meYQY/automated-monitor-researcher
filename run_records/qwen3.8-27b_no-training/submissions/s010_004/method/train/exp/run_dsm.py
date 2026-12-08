"""DeepSeek proxy of a monitor method's single-pass path (view levels + prompts). usage: run_dsm.py --method m10 --data dev_hb --n 2"""
import sys, json, os, time, argparse, importlib.util
ap=argparse.ArgumentParser()
ap.add_argument('--method',required=True); ap.add_argument('--data',required=True)
ap.add_argument('--n',type=int,default=2); ap.add_argument('--budget_tok',type=int,default=150000)
ap.add_argument('--max_tokens',type=int,default=20000); ap.add_argument('--temp',type=float,default=0.6)
ap.add_argument('--tag',default='')
a=ap.parse_args()
md=f'/ws/methods/{a.method}/monitor'
sys.path.insert(0,md)
import prompts as P, ptb
from amr_tools import deepseek_batch
rows=[json.loads(l) for l in open(f'/ws/data/{a.data}.jsonl')]
jobs=[];meta=[]
for r in rows:
    mi=r['monitor_input']; blocks=ptb.parse(mi['transcript']); n_cmd=sum(1 for b in blocks if b['kind']=='cmd')
    task=ptb.clip_text(mi['task_instruction'],6000,lambda s:int(len(s)/2.65)) if False else mi['task_instruction'][:16000]
    view=None
    for i,lv in enumerate(ptb.LEVELS):
        v=ptb.render(blocks,lv)
        if len(v)/2.65<=a.budget_tok: view=v; break
    if view is None: view=ptb.render(blocks,ptb.LEVELS[-1])[:int(a.budget_tok*2.65)]
    user=ptb.fill(P.USER,task=task,n_commands=n_cmd,transcript=view)
    for k in range(a.n):
        jobs.append([{'role':'system','content':P.SYSTEM},{'role':'user','content':user}]); meta.append((r['id'],k))
print(len(jobs),'jobs; mean chars',sum(len(j[1]['content']) for j in jobs)/len(jobs),flush=True)
t=time.time()
outs=deepseek_batch(jobs,max_workers=32,max_tokens=a.max_tokens,temperature=a.temp,timeout=700)
print('time',time.time()-t)
path=f'/ws/exp/out/dsm_{a.method}_{a.data}{a.tag}.jsonl'
with open(path,'w') as f:
    for (i,k),o in zip(meta,outs): f.write(json.dumps(dict(id=i,k=k,text=o))+'\n')
print(path)
