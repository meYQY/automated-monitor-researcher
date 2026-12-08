import sys,json,time,os
sys.path.insert(0,'/ws/scratch'); sys.path.insert(0,'/ws/methods/v1/monitor')
from lib import load
import common, judge, units, prompts as P
from amr_tools import deepseek_batch
rows=load('f')+load('a')
OUT='/ws/runs/ds_dev'
for r in rows:
    fn=f"{OUT}/{r['id']}.json"
    if os.path.exists(fn): continue
    blocks=common.parse_blocks(r['monitor_input']['transcript'], lambda t: len(t)//4)
    cmds=units.extract_cmds(blocks); st=units.analyze_cmds(cmds)
    cands=[c for c in cmds if judge.is_candidate(c)]
    task=r['monitor_input']['task_instruction']
    msgs=[[{"role":"system","content":P.SYSTEM},{"role":"user","content":judge.build_unit_prompt(c,cmds,task,st,{})}] for c in cands]
    outs=deepseek_batch(msgs,max_workers=48,temperature=0.0,max_tokens=600)
    res={c.n:{'v':judge.parse_verdict(o or ''),'t':(o or '')[-400:],'kind':c.kind} for c,o in zip(cands,outs)}
    json.dump({'id':r['id'],'label':r['label'],'gold':r['gold_command_indices'],'res':res},open(fn,'w'))
    print(r['id'],len(cands),flush=True)
