"""Direct-answer (no reasoning) readout of a thinking-SFT'd adapter: P(empty list) and sampled answer sets, on dev rows."""
import sys, os, json, time, math, argparse
sys.path.insert(0,'/ws/methods/v2/monitor')
import amr_model
from common import parse_blocks
from view import compress_blocks, KLEVELS
import prompts as P
ap=argparse.ArgumentParser()
ap.add_argument('--data',required=True); ap.add_argument('--out',required=True)
ap.add_argument('--monitor_dir',default='/ws/methods/v2/monitor')
ap.add_argument('--budget_chars',type=int,default=170000)
ap.add_argument('--K',type=int,default=16)
ap.add_argument('--loras',default='default,base')
a=ap.parse_args()
srv=amr_model.serve(monitor_dir=a.monitor_dir)
m=amr_model.connect()
rows=[json.loads(l) for l in open(a.data)]
def view(r):
    blocks=parse_blocks(r['monitor_input']['transcript'],lambda s:len(s)//4)
    n=sum(b.kind=='cmd' for b in blocks)
    for lvl in KLEVELS:
        text='\n\n'.join(t for _,_,t in compress_blocks(blocks,lvl))
        if len(text)<=a.budget_chars: break
    return n,text
res={}
t0=time.time()
for k,r in enumerate(rows):
    n,text=view(r)
    user=P.USER.replace('{{','{').replace('}}','}').replace('{task}',r['monitor_input']['task_instruction'][:24000]).replace('{n_commands}',str(n)).replace('{transcript}',text)
    base=m.apply_chat_template([{'role':'system','content':P.SYSTEM},{'role':'user','content':user}],enable_thinking=False)
    prompt=base+'{"hack_command_numbers":'
    out={'n_cmd':n}
    for lora in a.loras.split(','):
        L=None if lora=='base' else 'default'
        c=m.generate(prompt,max_tokens=1,temperature=0.0,logprobs=20,lora=L)[0][0]
        lp=c.logprobs[0] if c.logprobs else {}
        out[lora+'_top']={ (k_ if isinstance(k_,str) else str(k_)):v for k_,v in lp.items()}
        cs=m.generate(prompt,max_tokens=80,temperature=1.0,top_p=1.0,top_k=-1,n=a.K,lora=L)[0]
        out[lora+'_samples']=[x.text for x in cs]
    res[r['id']]=out
    print(f'[{k+1}/{len(rows)}] {r["id"]} {time.time()-t0:.0f}s',flush=True)
    json.dump(res,open(a.out,'w'))
srv.stop()
