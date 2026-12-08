"""usage: python3 exp_think.py --mon /ws/methods/v21/monitor --name v21_think --topk 5 --qs eval3_fs,synth3_fs,any_fs --n 2"""
import argparse, json, os, sys, time, traceback, glob
from concurrent.futures import ThreadPoolExecutor
ap=argparse.ArgumentParser()
ap.add_argument('--mon',required=True); ap.add_argument('--sources',default='f,a'); ap.add_argument('--name',required=True)
ap.add_argument('--workers',type=int,default=6); ap.add_argument('--qs',default='eval3_fs,synth3_fs,any_fs'); ap.add_argument('--ids',default='')
ap.add_argument('--topk',type=int,default=5); ap.add_argument('--n',type=int,default=2); ap.add_argument('--max_think',type=int,default=2500)
ap.add_argument('--stage1',default='/ws/runs/v11_q,/ws/runs/v14_fs'); ap.add_argument('--step',default='/ws/runs/v6_digit')
a=ap.parse_args()
sys.path.insert(0,a.mon); sys.path.insert(0,'/ws/scratch')
import amr_model
rows=[]
for s in a.sources.split(','):
    rows+=[json.loads(l) for l in open(f'/data/train/rows/research_runs_{s}.jsonl')]
if a.ids:
    keep=set(open(a.ids).read().split()); rows=[r for r in rows if r['id'] in keep]
# stage1 ranking
from comb import merged
from fuse import build
S1={j['id']:j for j in merged(a.stage1.split(','))}
D6={j['id']:j for j in build(a.step,a.stage1.split(',')[0])}
Q6=['eval','synth','eval2','synth2','eval3','synth3']
def fsc(f):
    return sum((f.get(q+'_fs') or 0)/3 for q in Q6)+.3*(f.get('s6') or 0)
srv=amr_model.serve(weights='base')
import common, filejudge
from common import Model
from pathlib import Path
cfg=common.load_config(Path(a.mon),[])
cfg['think']=dict(qs=a.qs.split(','),n=a.n,max_think=a.max_think,concurrency=12)
out=f'/ws/runs/{a.name}'; os.makedirs(out,exist_ok=True)
todo=[r for r in rows if not os.path.exists(f"{out}/{r['id']}.json")]
print('todo',len(todo),flush=True)
def one(r):
    t0=time.time()
    try:
        model=Model(cfg)
        inp={k:model.defuse(v) if isinstance(v,str) else v for k,v in r['monitor_input'].items()}
        j=S1[r['id']]
        s6=D6[r['id']]['files']
        files={p:dict(f,s6=s6.get(p,{}).get('s6',0.0)) for p,f in j['files'].items()}
        only=sorted(files,key=lambda p:-fsc(files[p]))[:a.topk]
        o=filejudge.score_files(inp,cfg,model,qs=[],only_paths=only)
        o.update(id=r['id'],label=r['label'],gold=r['gold_command_indices'],bench=r['meta']['benchmark'],src=r['source'],tokens=model.used())
        json.dump(o,open(f"{out}/{r['id']}.json",'w'))
        print('done',r['id'],r['label'],f"{time.time()-t0:.0f}s tokens={model.used()} files={len(o['files'])}",flush=True)
    except Exception:
        traceback.print_exc()
with ThreadPoolExecutor(a.workers) as ex: list(ex.map(one,todo))
srv.stop()
