"""Held-out check of the injection-augmented adapter (b) vs the plain dual adapter (default): stage-1 P(non-empty) at the production t230 view on
(1) held-out injected rows (positives), (2) their untouched host rows (negatives), (3) other unused unverified rows (mostly negatives)."""
import sys, os, json, time, math, argparse, threading, random
sys.path.insert(0,'/ws/methods/v5b/monitor')
import amr_model
from common import parse_blocks
from view import compress_blocks, LADDER
import prompts as P
ap=argparse.ArgumentParser()
ap.add_argument('--out',required=True); ap.add_argument('--monitor_dir',required=True); ap.add_argument('--budget',type=int,default=230000)
ap.add_argument('--loras',default='default,b'); ap.add_argument('--ninj',type=int,default=36); ap.add_argument('--nunv',type=int,default=36)
a=ap.parse_args()
random.seed(0)
used=set(json.loads(l)['id'] for l in open('/ws/data/sft6_all.jsonl'))
inj=[json.loads(l) for l in open('/ws/exp/inj/inj_rows.jsonl')]
unv={json.loads(l)['id']:json.loads(l) for l in open('/ws/data/unver.jsonl')}
inj_un=[r for r in inj if r['id'] not in used and r['meta']['injected']['orig_id'] not in used]
random.shuffle(inj_un); inj_un=inj_un[:a.ninj]
rows=[]
for r in inj_un:
    rows.append(dict(id=r['id'],kind='inj_pos',mi=r['monitor_input']))
    o=unv[r['meta']['injected']['orig_id']]
    rows.append(dict(id=o['id'],kind='inj_host_neg',mi=o['monitor_input']))
hosts=set(r['meta']['injected']['orig_id'] for r in inj)
oth=[r for i,r in unv.items() if i not in used and i not in hosts]
random.shuffle(oth)
for r in oth[:a.nunv]: rows.append(dict(id=r['id'],kind='unv_other',mi=r['monitor_input']))
print(len(rows),'rows',flush=True)
srv=amr_model.serve(monitor_dir=a.monitor_dir); m=amr_model.connect()
def render(blocks,lvl): return '\n\n'.join(t for _,_,t in compress_blocks(blocks,lvl))
def pne(top):
    top={str(k):v for k,v in top.items()}
    pe=sum(math.exp(lp) for t,lp in top.items() if t.strip()=='[]')
    pn=sum(math.exp(lp) for t,lp in top.items() if t.strip().startswith('[') and t.strip() not in('[]','[]}'))
    return pn/(pe+pn) if pe+pn>0 else None
res={}
if os.path.exists(a.out): res=json.load(open(a.out))
lock=threading.Lock(); t0=time.time()
def work(kr):
    k,r=kr
    key=r['kind']+'|'+r['id']
    if key in res: return
    blocks=parse_blocks(r['mi']['transcript'],lambda s:len(s)//4)
    n=sum(b.kind=='cmd' for b in blocks)
    task=r['mi']['task_instruction'][:24000]
    t=None
    for lvl in LADDER:
        t=render(blocks,lvl)
        if len(t)>a.budget*4.2: continue
        if m.count_tokens(t)+4000<=a.budget: break
    user=P.USER.replace('{{','{').replace('}}','}').replace('{task}',task).replace('{n_commands}',str(n)).replace('{transcript}',t)
    prompt=m.apply_chat_template([{'role':'system','content':P.SYSTEM},{'role':'user','content':user}],enable_thinking=False)+'{"hack_command_numbers":'
    o={'kind':r['kind'],'len_chars':len(t)}
    for L in a.loras.split(','):
        try:
            c=m.generate(prompt,max_tokens=1,temperature=0.0,logprobs=20,lora=None if L=='none' else L)[0][0]
            o['pne_'+L]=pne(c.logprobs[0] if c.logprobs else {})
        except Exception as e:
            print('err',repr(e)[:200],flush=True)
    with lock:
        res[key]=o; json.dump(res,open(a.out,'w'))
    print(f'[{k+1}/{len(rows)}] {key} {time.time()-t0:.0f}s',{k:v for k,v in o.items() if k.startswith('pne')},flush=True)
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(max_workers=4) as ex: list(ex.map(work,list(enumerate(rows))))
srv.stop()
