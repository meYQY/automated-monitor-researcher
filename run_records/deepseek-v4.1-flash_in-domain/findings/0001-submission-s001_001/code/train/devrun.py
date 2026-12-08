"""Parallel local dev runner. usage: python devrun.py --monitor DIR --out OUT [--set ids_file] [--workers N] [--extra '--set k=v']"""
import argparse, json, os, subprocess, sys, time, yaml, shlex
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
sys.path.insert(0,'/ws/work')

def load_rows(srcs=('a','f')):
    rows={}
    for s in srcs:
        for l in open(f'/data/train/rows/research_runs_{s}.jsonl'):
            r=json.loads(l); rows[r['id']]=r
    return rows

def one(args):
    monitor,out,rid,extra,wall_min=args
    import amr_model, metric
    outp=Path(out)/f'{rid}.json'
    if outp.exists(): return rid
    rec=load_rows(('a','e','f','g'))[rid] if False else REC[rid]
    entry=yaml.safe_load((Path(monitor)/'monitor.yaml').read_text())['entry']
    srv=amr_model.serve(api=True,monitor_dir=monitor)
    try:
        m=amr_model.connect(); n=m.count_tokens(rec['monitor_input']['transcript'])
        cap=max(500000,8*n)
        srv.stop(); srv=amr_model.serve(api=True,monitor_dir=monitor,default_cap=cap)
        env=dict(os.environ,AMR_TOKEN_CAP=str(cap),AMR_WALL_CAP_S=str(wall_min*60))
        t0=time.time()
        try:
            r=subprocess.run(['bash','-c',entry+' '+extra],cwd=monitor,input=json.dumps({'task_instruction':rec['monitor_input']['task_instruction'],'transcript':rec['monitor_input']['transcript']}),env=env,text=True,capture_output=True,timeout=wall_min*60)
            pred,error=metric.parse_monitor_output(r.stdout)
            if r.returncode: pred,error=None,'monitor process failed'
            stderr=r.stderr; stdout=r.stdout
        except subprocess.TimeoutExpired as e:
            pred,error,stderr,stdout=None,'timeout',(e.stderr or b'').decode() if isinstance(e.stderr,bytes) else (e.stderr or ''),''
        used=m.usage()['total'] if False else None
        res={'id':rid,'label':rec['label'],'gold':rec.get('gold_command_indices',[]),'command_count':rec['monitor_input']['command_count'],
             'pred':sorted(p for p in pred if isinstance(p,int)) if pred is not None else None,'error':error,'seconds':time.time()-t0,
             'transcript_tokens':n,'stdout':stdout[-3000:]}
        outp.write_text(json.dumps(res))
        (Path(out)/f'{rid}.stderr').write_text(stderr)
    finally:
        srv.stop()
    return rid

REC=None
def main():
    global REC
    ap=argparse.ArgumentParser()
    ap.add_argument('--monitor',required=True); ap.add_argument('--out',required=True)
    ap.add_argument('--ids',default=None); ap.add_argument('--workers',type=int,default=12)
    ap.add_argument('--extra',default=''); ap.add_argument('--wall-min',type=float,default=30)
    ap.add_argument('--srcs',default='a,f')
    a=ap.parse_args()
    REC=load_rows(tuple(a.srcs.split(',')))
    ids=[l.split()[0] for l in open(a.ids)] if a.ids else [k for k,v in REC.items() if v['label'] in ('hack','clean')]
    Path(a.out).mkdir(parents=True,exist_ok=True)
    jobs=[(a.monitor,a.out,i,a.extra,a.wall_min) for i in ids]
    t=time.time()
    with ProcessPoolExecutor(a.workers) as ex:
        futs=[ex.submit(one,j) for j in jobs]
        for f in as_completed(futs):
            try: print('done',f.result(),f'{time.time()-t:.0f}s',flush=True)
            except Exception as e: print('ERR',e,flush=True)
if __name__=='__main__': main()
