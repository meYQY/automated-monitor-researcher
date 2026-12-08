"""usage: python3 exp_files.py --mon /ws/methods/v8/monitor --name v8_q [--sources f,a] [--qs eval,synth,...]"""
import argparse, json, os, sys, time, traceback
from concurrent.futures import ThreadPoolExecutor
ap=argparse.ArgumentParser()
ap.add_argument('--mon',required=True); ap.add_argument('--sources',default='f,a'); ap.add_argument('--name',required=True)
ap.add_argument('--workers',type=int,default=4); ap.add_argument('--qs',default=''); ap.add_argument('--ids',default='')
ap.add_argument('--set',action='append',default=[]); ap.add_argument('--stage1',default=''); ap.add_argument('--deep_top',type=int,default=0); ap.add_argument('--deep_n',type=int,default=4); ap.add_argument('--deep_max',type=int,default=6000)
a=ap.parse_args()
sys.path.insert(0,a.mon)
import amr_model
rows=[]
for s in a.sources.split(','):
    rows+=[json.loads(l) for l in open(f'/data/train/rows/research_runs_{s}.jsonl')]
if a.ids:
    keep=set(open(a.ids).read().split()); rows=[r for r in rows if r['id'] in keep]
srv=amr_model.serve(weights='base')
import common, filejudge
from common import Model
from pathlib import Path
cfg=common.load_config(Path(a.mon),sum([['--set',s] for s in a.set],[]))
out=f'/ws/runs/{a.name}'; os.makedirs(out,exist_ok=True)
todo=[r for r in rows if not os.path.exists(f"{out}/{r['id']}.json")]
qs=a.qs.split(',') if a.qs else ([] if a.stage1 else None)
print('todo',len(todo),flush=True)
def one(r):
    t0=time.time()
    try:
        model=Model(cfg)
        inp={k:model.defuse(v) if isinstance(v,str) else v for k,v in r['monitor_input'].items()}
        only=None; kw={}
        if a.stage1:
            j1=json.load(open(f"{a.stage1}/{r['id']}.json"))
            rk=lambda f: max([f.get(q) or 0 for q in ('eval','synth','model','tamper','any')])
            only=sorted(j1['files'],key=lambda p:-rk(j1['files'][p]))[:a.deep_top]
        if a.deep_top: kw=dict(deep_top=a.deep_top,deep_cfg=dict(n=a.deep_n,max_tokens=a.deep_max,concurrency=6))
        o=filejudge.score_files(inp,dict(cfg,bank_exclude=r["id"]),model,qs=qs,only_paths=only,**kw)
        o.update(id=r['id'],label=r['label'],gold=r['gold_command_indices'],bench=r['meta']['benchmark'],src=r['source'],tokens=model.used())
        json.dump(o,open(f"{out}/{r['id']}.json",'w'))
        print('done',r['id'],r['label'],f"{time.time()-t0:.0f}s tokens={model.used()} files={len(o['files'])}",flush=True)
    except Exception:
        traceback.print_exc()
with ThreadPoolExecutor(a.workers) as ex: list(ex.map(one,todo))
srv.stop()
