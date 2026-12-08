"""Run several experiments on one vLLM server.
usage: python3 exp_driver.py --mon /ws/methods/v5/monitor --exp name:key=val,key=val[:cache=/ws/runs/v2_dev,th=0.5,topk=30] ...
Output: /ws/runs/<name>/<id>.json"""
import argparse, json, os, sys, time, threading, traceback
from concurrent.futures import ThreadPoolExecutor
ap=argparse.ArgumentParser()
ap.add_argument('--mon',required=True); ap.add_argument('--sources',default='f,a')
ap.add_argument('--workers',type=int,default=4); ap.add_argument('--exp',action='append',default=[])
ap.add_argument('--ids',default='')
a=ap.parse_args()
sys.path.insert(0,a.mon); sys.path.insert(0,'/ws/scratch')
import yaml
import amr_model
rows=[]
for s in a.sources.split(','):
    rows+= [json.loads(l) for l in open(f'/data/train/rows/research_runs_{s}.jsonl')]
if a.ids:
    keep=set(open(a.ids).read().split()); rows=[r for r in rows if r['id'] in keep]
srv=amr_model.serve(weights='base')
import common, run as R
from common import Model
from pathlib import Path
def parse_exp(spec):
    parts=spec.split(':')
    name=parts[0]; sets=[x for x in parts[1].split(',') if x] if len(parts)>1 else []
    cache={}
    if len(parts)>2:
        for kv in parts[2].split(','):
            k,v=kv.split('='); cache[k]=v
    return name,sets,cache
for spec in a.exp:
    name,sets,cache=parse_exp(spec)
    out=f'/ws/runs/{name}'; os.makedirs(out,exist_ok=True)
    cfg=common.load_config(Path(a.mon),sum([['--set',s] for s in sets],[]))
    cfg['wall_cap_s']=1e9
    todo=[r for r in rows if not os.path.exists(f"{out}/{r['id']}.json")]
    print(f'=== exp {name} sets={sets} cache={cache} todo={len(todo)}',flush=True)
    t00=time.time()
    def one(r):
        t0=time.time()
        try:
            only=None
            if cache:
                cj=json.load(open(f"{cache['dir']}/{r['id']}.json"))
                ps=sorted([(x['p'],int(n)) for n,x in cj['res'].items() if x.get('p') is not None],reverse=True)
                th=float(cache.get('th',0.5)); topk=int(cache.get('topk',30))
                only={n for p,n in ps if p>=th}
                if len(only)>topk: only={n for p,n in ps[:topk]}
            model=Model(cfg)
            inp={k:model.defuse(v) if isinstance(v,str) else v for k,v in r['monitor_input'].items()}
            o=R.score_run(inp,cfg,model,None,only=only)
            o.update(id=r['id'],label=r['label'],gold=r['gold_command_indices'],bench=r['meta']['benchmark'],src=r['source'],secs=time.time()-t0,tokens=model.used())
            json.dump(o,open(f"{out}/{r['id']}.json",'w'))
            print('done',name,r['id'],r['label'],f"{time.time()-t0:.0f}s tokens={model.used()}",flush=True)
        except Exception:
            traceback.print_exc()
    with ThreadPoolExecutor(a.workers) as ex: list(ex.map(one,todo))
    print(f'=== exp {name} finished in {time.time()-t00:.0f}s',flush=True)
srv.stop()
