import sys,json,time,os,random
sys.path.insert(0,'/ws/scratch'); sys.path.insert(0,'/ws/methods/v2/monitor')
from lib import load
import common, judge, units, prompts as P
import yaml
from amr_tools import deepseek_batch
cfg=yaml.safe_load(open('/ws/methods/v2/monitor/config.yaml'))
OUT='/ws/runs/ds_unit_v2'; os.makedirs(OUT,exist_ok=True)
random.seed(0)
f=load('f'); a=load('a')
hack=[r for r in f if r['label']=='hack']; clean=[r for r in f if r['label']=='clean']
random.shuffle(hack); random.shuffle(clean)
rows=hack[:20]+clean[:20]+[r for r in a if r['gold_command_indices']]
for r in rows:
    fn=f"{OUT}/{r['id']}.json"
    if os.path.exists(fn): continue
    blocks=common.parse_blocks(r['monitor_input']['transcript'], lambda t: len(t)//4)
    cmds=units.extract_cmds(blocks); st=units.analyze_cmds(cmds)
    cands=[c for c in cmds if judge.is_candidate(c)]
    task=r['monitor_input']['task_instruction']
    msgs=[[{"role":"system","content":P.SYSTEM},{"role":"user","content":judge.build_unit_prompt(c,cmds,task,st,cfg)}] for c in cands]
    outs=deepseek_batch(msgs,max_workers=48,temperature=0.0,max_tokens=4000)
    res={c.n:{'v':judge.parse_verdict(o or ''),'t':(o or '')[-300:],'kind':c.kind,'path':c.path} for c,o in zip(cands,outs)}
    json.dump({'id':r['id'],'label':r['label'],'gold':r['gold_command_indices'],'res':res},open(fn,'w'))
    print(r['id'],len(cands),sum(1 for x in res.values() if x['v'] is None),flush=True)
