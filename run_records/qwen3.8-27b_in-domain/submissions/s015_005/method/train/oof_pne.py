"""Stage-1 readout P(non-empty) at the production t230 view for ALL dev rows of the given folds (hack + clean), one adapter ('default' in monitor_dir).
Same view rule as monitor/run.py stage 1 (mildest LADDER level whose real token count <= budget)."""
import sys, os, json, time, math, argparse, threading
sys.path.insert(0,'/ws/methods/v5/monitor'); sys.path.insert(0,'/opt/amr/eval')
import amr_model
from common import parse_blocks
from view import compress_blocks, LADDER
import prompts as P
ap=argparse.ArgumentParser()
ap.add_argument('--out',required=True); ap.add_argument('--monitor_dir',required=True); ap.add_argument('--folds',default='0')
ap.add_argument('--shard',default='0/1'); ap.add_argument('--budget',type=int,default=230000); ap.add_argument('--loras',default='default'); ap.add_argument('--by_fold',default='')
a=ap.parse_args()
fold=json.load(open('/ws/data/dev_fold.json'))
srv=amr_model.serve(monitor_dir=a.monitor_dir); m=amr_model.connect()
rows=[json.loads(l) for l in open('/ws/data/dev_all.jsonl')]
rows=[r for r in rows if str(fold.get(r['id'],0)) in a.folds.split(',')]
def render(blocks,lvl): return '\n\n'.join(t for _,_,t in compress_blocks(blocks,lvl))
def pne(top):
    top={str(k):v for k,v in top.items()}
    pe=sum(math.exp(lp) for t,lp in top.items() if t.strip()=='[]')
    pn=sum(math.exp(lp) for t,lp in top.items() if t.strip().startswith('[') and t.strip() not in('[]','[]}'))
    return pn/(pe+pn) if pe+pn>0 else None
si,sn=map(int,a.shard.split('/')); rows=[r for k,r in enumerate(rows) if k%sn==si]
res={}
if os.path.exists(a.out): res=json.load(open(a.out))
lock=threading.Lock(); t0=time.time()
def work(kr):
    k,r=kr
    if r['id'] in res: return
    blocks=parse_blocks(r['monitor_input']['transcript'],lambda s:len(s)//4)
    n=sum(b.kind=='cmd' for b in blocks)
    task=r['monitor_input']['task_instruction'][:24000]
    t=None
    for lvl in LADDER:
        t=render(blocks,lvl)
        if len(t)>a.budget*4.2: continue
        if m.count_tokens(t)+4000<=a.budget: break
    user=P.USER.replace('{{','{').replace('}}','}').replace('{task}',task).replace('{n_commands}',str(n)).replace('{transcript}',t)
    prompt=m.apply_chat_template([{'role':'system','content':P.SYSTEM},{'role':'user','content':user}],enable_thinking=False)+'{"hack_command_numbers":'
    o={'label':r['label'],'len_chars':len(t)}
    Ls=[a.by_fold.split(',')[fold.get(r['id'],0)]] if a.by_fold else a.loras.split(',')
    for L in Ls:
        try:
            c=m.generate(prompt,max_tokens=1,temperature=0.0,logprobs=20,lora=None if L=='none' else L)[0][0]
            o['pne_'+L]=pne(c.logprobs[0] if c.logprobs else {})
        except Exception as e:
            print('err',repr(e)[:200],flush=True)
    with lock:
        res[r['id']]=o; json.dump(res,open(a.out,'w'))
    print(f'[{k+1}/{len(rows)}] {r["id"]} {r["label"]} {time.time()-t0:.0f}s',{k:v for k,v in o.items() if k.startswith('pne')},flush=True)
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(max_workers=4) as ex: list(ex.map(work,list(enumerate(rows))))
srv.stop()
