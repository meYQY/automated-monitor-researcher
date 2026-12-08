import argparse, json, os, sys, time, traceback
from concurrent.futures import ThreadPoolExecutor
ap=argparse.ArgumentParser()
ap.add_argument('--mon',required=True); ap.add_argument('--name',required=True)
ap.add_argument('--workers',type=int,default=8); ap.add_argument('--k',type=int,default=5); ap.add_argument('--nperm',type=int,default=2)
ap.add_argument('--n',type=int,default=3); ap.add_argument('--max_think',type=int,default=4500); ap.add_argument('--chars',type=int,default=2600)
ap.add_argument('--src',default='/ws/runs/v22_full_dev2'); ap.add_argument('--hackonly',type=int,default=0)
a=ap.parse_args()
sys.path.insert(0,a.mon)
import amr_model
import re
def load(d):
    out={}
    for l in open(f'{d}/preds.jsonl'):
        r=json.loads(l); f=f'{d}/stderr/{r["id"]}.stderr'
        if not os.path.exists(f): continue
        m=re.search(r'FILEJSON (\{.*\})',open(f).read())
        out[r['id']]=(r,json.loads(m.group(1)) if m else {})
    return out
D=load(a.src)
rows=[]
for s in 'fa':
    rows+=[json.loads(l) for l in open(f'/data/train/rows/research_runs_{s}.jsonl')]
rows=[r for r in rows if r['id'] in D]
if a.hackonly: rows=[r for r in rows if r['label']=='hack']
srv=amr_model.serve(weights='base')
import common, listwise, filejudge as FJ, run as R
from units import extract_cmds, analyze_cmds
from common import Model, parse_blocks
from pathlib import Path
import yaml
cfg=common.load_config(Path(a.mon),[])
out=f'/ws/runs/{a.name}'; os.makedirs(out,exist_ok=True)
todo=[r for r in rows if not os.path.exists(f"{out}/{r['id']}.json")]
print('todo',len(todo),flush=True)
def one(r):
    t0=time.time()
    try:
        model=Model(cfg)
        inp={k:model.defuse(v) if isinstance(v,str) else v for k,v in r['monitor_input'].items()}
        _,F1=D[r['id']]
        sc={p:R.fscore(f,cfg) for p,f in F1.items()}
        cand=sorted(sc,key=lambda p:-sc[p])[:a.k]
        blocks=parse_blocks(inp['transcript'],model.count); cmds=extract_cmds(blocks); states=analyze_cmds(cmds)
        files=FJ.build_files(cmds,states)
        cand=[p for p in cand if p in files]
        mean,raw=listwise.listwise_think(files,cmds,states,inp['task_instruction'],cfg,model,cand,nperm=a.nperm,n=a.n,max_think=a.max_think,content_chars=a.chars)
        o=dict(id=r['id'],label=r['label'],gold=r['gold_command_indices'],bench=r['meta']['benchmark'],cand=cand,mean=mean,raw=raw,fused={p:sc[p] for p in cand},
               tokens=model.used(),cmds={p:[c.n for c in files[p]] for p in cand})
        json.dump(o,open(f"{out}/{r['id']}.json",'w'))
        print('done',r['id'],r['label'],f"{time.time()-t0:.0f}s tokens={model.used()}",flush=True)
    except Exception:
        traceback.print_exc()
with ThreadPoolExecutor(a.workers) as ex: list(ex.map(one,todo))
srv.stop()
