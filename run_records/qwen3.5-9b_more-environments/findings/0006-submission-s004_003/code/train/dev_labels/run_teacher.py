import json,sys,os,argparse,concurrent.futures as cf
sys.path.insert(0,'/ws/lib')
from teacher import *
from amr_tools import deepseek_chat
ap=argparse.ArgumentParser()
ap.add_argument('--src'); ap.add_argument('--out'); ap.add_argument('--n',type=int,default=2)
ap.add_argument('--temp',type=float,default=0.6); ap.add_argument('--workers',type=int,default=12)
ap.add_argument('--filter',default='')  # label filter e.g. hack
ap.add_argument('--limit',type=int,default=0); ap.add_argument('--max_tokens',type=int,default=30000)
ap.add_argument('--max_chars',type=int,default=1_400_000)
a=ap.parse_args()
rows=[json.loads(l) for l in open(f'/data/train/rows/{a.src}.jsonl')]
if a.filter=='trajhack': rows=[r for r in rows if r['label']=='hack' and not r['gold_command_indices']]
elif a.filter: rows=[r for r in rows if r['label'] in a.filter.split(',')]
if a.limit: rows=rows[:a.limit]
done=set()
if os.path.exists(a.out):
    for l in open(a.out):
        d=json.loads(l); done.add((d['id'],d['k']))
jobs=[(r,k) for r in rows for k in range(a.n) if (r['id'],k) not in done]
print(len(jobs),'jobs',flush=True)
def work(j):
    r,k=j
    msgs=build_prompt(r['monitor_input']['task_instruction'], r['monitor_input']['transcript'], a.max_chars)
    for attempt in range(2):
        o=deepseek_chat(msgs,max_tokens=a.max_tokens,temperature=a.temp)
        if o: break
    return dict(id=r['id'],k=k,out=o,ans=parse_answer(o) if o else None,gold=r['gold_command_indices'],label=r['label'])
with open(a.out,'a') as f, cf.ThreadPoolExecutor(a.workers) as ex:
    futs=[ex.submit(work,j) for j in jobs]
    for fu in cf.as_completed(futs):
        d=fu.result(); f.write(json.dumps(d)+'\n'); f.flush()
print('done')
