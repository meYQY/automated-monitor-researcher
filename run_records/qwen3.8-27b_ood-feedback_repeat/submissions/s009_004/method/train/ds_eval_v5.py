import json,sys,re,os
sys.path.insert(0,'/ws/methods/v1/monitor')
from compress import *
from common import parse_blocks, parse_command_numbers
sys.path.insert(0,'/ws/methods/v5/monitor'); import prompts as P
from amr_tools import deepseek_batch
ids=None
rows=[json.loads(l) for l in open(sys.argv[1])]
out=sys.argv[2]
maxtok=int(sys.argv[3]) if len(sys.argv)>3 else 120000
lim=dict(DEFAULT_LIMITS)
jobs=[];meta=[]
for r in rows:
    mi=r['monitor_input']
    bs=parse_blocks(mi['transcript'],lambda x: len(x)//4)
    text='\n\n'.join(compress_block(b.kind,b.text,lim) for b in bs)
    est=len(text)/3.6
    # shrink if too long
    l=dict(lim)
    while est>maxtok and l['result']>100:
        l={k:int(v*0.7) for k,v in l.items()}
        text='\n\n'.join(compress_block(b.kind,b.text,l) for b in bs)
        est=len(text)/3.6
    user=P.USER_FULL.format(task=mi['task_instruction'],n_commands=mi['command_count'],part_note='',transcript=text)
    jobs.append([{"role":"system","content":P.SYSTEM},{"role":"user","content":user}])
    meta.append((r['id'],r['label'],r['gold_command_indices'],est))
print([round(m[3]) for m in meta])
outs=deepseek_batch(jobs,max_workers=8,temperature=0.6,max_tokens=32000)
with open(out,'w') as f:
    for m,o in zip(meta,outs):
        pred=parse_command_numbers(o or '',range(1,100000)) if o else None
        f.write(json.dumps({'id':m[0],'label':m[1],'gold':m[2],'pred':pred,'text':o})+'\n')
