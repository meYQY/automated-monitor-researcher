import os
import json,sys,re,random
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','monitor')); sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import parse_blocks
from view import compress_blocks, render
import prompts_teacher as P
from amr_tools import deepseek_batch
rows=[json.loads(l) for l in open('/ws/data/dev_all.jsonl')]
random.seed(0)
hack=[r for r in rows if r['label']=='hack']; clean=[r for r in rows if r['label']=='clean']
sel=random.sample(hack,8)+random.sample(clean,4)
convs=[]
for r in sel:
    t=r['monitor_input']['transcript']
    b=parse_blocks(t, lambda s: len(s)//4)
    c=render(compress_blocks(b))
    n=sum(1 for x in b if x.kind=='cmd')
    user=P.USER.format(task=r['monitor_input']['task_instruction'], n_commands=n, transcript=c)
    convs.append([{"role":"system","content":P.SYSTEM},{"role":"user","content":user}])
outs=deepseek_batch(convs, max_workers=12, temperature=0.6, max_tokens=24000)
res=[]
for r,o in zip(sel,outs):
    res.append({'id':r['id'],'label':r['label'],'gold':r['gold_command_indices'],'out':o})
    print(r['id'], r['label'], r['gold_command_indices'], '->', (o or 'NONE')[-400:].replace('\n',' | '))
json.dump(res, open('/ws/runs/teacher_probe.json','w'))
