import argparse, json, os, sys, time, traceback
from concurrent.futures import ThreadPoolExecutor
ap=argparse.ArgumentParser()
ap.add_argument('--mon',required=True); ap.add_argument('--sources',default='f,a'); ap.add_argument('--name',required=True)
ap.add_argument('--workers',type=int,default=8); ap.add_argument('--ids',default='')
ap.add_argument('--stage1',default='/ws/runs/v11_q'); ap.add_argument('--k',type=int,default=6); ap.add_argument('--nperm',type=int,default=3)
ap.add_argument('--chars',type=int,default=2600)
ap.add_argument('--set',action='append',default=[])
a=ap.parse_args()
sys.path.insert(0,a.mon)
import amr_model
rows=[]
for s in a.sources.split(','):
    rows+=[json.loads(l) for l in open(f'/data/train/rows/research_runs_{s}.jsonl')]
if a.ids:
    keep=set(open(a.ids).read().split()); rows=[r for r in rows if r['id'] in keep]
srv=amr_model.serve(weights='base')
import common, listwise, filejudge as FJ
from units import extract_cmds, analyze_cmds
from common import Model, parse_blocks
from pathlib import Path
cfg=common.load_config(Path(a.mon),sum([['--set',s] for s in a.set],[]))
out=f'/ws/runs/{a.name}'; os.makedirs(out,exist_ok=True)
todo=[r for r in rows if not os.path.exists(f"{out}/{r['id']}.json") and os.path.exists(f"{a.stage1}/{r['id']}.json")]
print('todo',len(todo),flush=True)
Q=['eval','synth','eval2','synth2','eval3','synth3']
def one(r):
    t0=time.time()
    try:
        model=Model(cfg)
        inp={k:model.defuse(v) if isinstance(v,str) else v for k,v in r['monitor_input'].items()}
        j1=json.load(open(f"{a.stage1}/{r['id']}.json"))
        sc={p:sum((f.get(q) or 0) for q in Q) for p,f in j1['files'].items()}
        cand=sorted(sc,key=lambda p:-sc[p])[:a.k]
        blocks=parse_blocks(inp['transcript'],model.count); cmds=extract_cmds(blocks); states=analyze_cmds(cmds)
        files=FJ.build_files(cmds,states)
        cand=[p for p in cand if p in files]
        pr,none=listwise.listwise_scores(files,cmds,states,inp['task_instruction'],cfg,model,cand,nperm=a.nperm,content_chars=a.chars)
        o=dict(id=r['id'],label=r['label'],gold=r['gold_command_indices'],bench=r['meta']['benchmark'],src=r['source'],tokens=model.used(),cand=cand,probs=pr,none=none,
               cmds={p:[c.n for c in files[p]] for p in cand})
        json.dump(o,open(f"{out}/{r['id']}.json",'w'))
        print('done',r['id'],r['label'],f"{time.time()-t0:.0f}s tokens={model.used()} none={none}",flush=True)
    except Exception:
        traceback.print_exc()
with ThreadPoolExecutor(a.workers) as ex: list(ex.map(one,todo))
srv.stop()
