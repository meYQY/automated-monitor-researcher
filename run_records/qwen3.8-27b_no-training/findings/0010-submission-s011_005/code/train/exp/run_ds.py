import sys, json, os, time, argparse, importlib
sys.path.insert(0,'/ws/exp'); sys.path.insert(0,'/ws/baselines/single_pass/monitor')
from common_ds import *
from amr_tools import deepseek_batch
ap=argparse.ArgumentParser()
ap.add_argument('--variant',required=True)
ap.add_argument('--n',type=int,default=1)
ap.add_argument('--max_chars',type=int,default=700000)
ap.add_argument('--temp',type=float,default=0.6)
ap.add_argument('--max_tokens',type=int,default=16000)
ap.add_argument('--only',default='')
a=ap.parse_args()
V=importlib.import_module('variants.'+a.variant)
rows=[r for r in load_dev() if r['label']!='unverified']
if a.only: rows=[r for r in rows if r['id'] in a.only.split(',')]
jobs=[];meta=[]
for r in rows:
    for k in range(a.n):
        msgs=V.build(r)
        jobs.append(msgs); meta.append((r['id'],k))
print(len(jobs),'jobs; mean chars',sum(sum(len(m['content']) for m in j) for j in jobs)/len(jobs))
t=time.time()
outs=deepseek_batch(jobs,max_workers=32,max_tokens=a.max_tokens,temperature=a.temp)
print('time',time.time()-t)
path=f'/ws/exp/out/{a.variant}.jsonl'
with open(path,'w') as f:
    for (i,k),o in zip(meta,outs): f.write(json.dumps(dict(id=i,k=k,text=o))+'\n')
