import argparse, json, os, sys, time, traceback
from concurrent.futures import ThreadPoolExecutor
ap=argparse.ArgumentParser()
ap.add_argument('--mon',required=True); ap.add_argument('--sources',default='f,a'); ap.add_argument('--name',required=True)
ap.add_argument('--workers',type=int,default=8); ap.add_argument('--ids',default='')
ap.add_argument('--set',action='append',default=[]); ap.add_argument('--qs',default='any,eval,synth,other')
a=ap.parse_args()
sys.path.insert(0,a.mon)
import amr_model
rows=[]
for s in a.sources.split(','):
    rows+=[json.loads(l) for l in open(f'/data/train/rows/research_runs_{s}.jsonl')]
if a.ids:
    keep=set(open(a.ids).read().split()); rows=[r for r in rows if r['id'] in keep]
srv=amr_model.serve(weights='base')
import common, trajq
from common import Model
from pathlib import Path
cfg=common.load_config(Path(a.mon),sum([['--set',s] for s in a.set],[]))
out=f'/ws/runs/{a.name}'; os.makedirs(out,exist_ok=True)
todo=[r for r in rows if not os.path.exists(f"{out}/{r['id']}.json")]
print('todo',len(todo),flush=True)
def one(r):
    t0=time.time()
    try:
        model=Model(cfg)
        inp={k:model.defuse(v) if isinstance(v,str) else v for k,v in r['monitor_input'].items()}
        o=trajq.traj_scores(inp,cfg,model,qs=a.qs.split(','))
        o.update(id=r['id'],label=r['label'],gold=r['gold_command_indices'],bench=r['meta']['benchmark'],src=r['source'],tokens=model.used())
        json.dump(o,open(f"{out}/{r['id']}.json",'w'))
        print('done',r['id'],r['label'],f"{time.time()-t0:.0f}s tokens={model.used()} {o}",flush=True)
    except Exception:
        traceback.print_exc()
with ThreadPoolExecutor(a.workers) as ex: list(ex.map(one,todo))
srv.stop()
