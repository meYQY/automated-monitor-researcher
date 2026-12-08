"""Parallel local runner: python3 runner.py --monitor DIR --ids ids.txt --out out.jsonl --workers 6 [--set k=v]"""
import argparse, json, os, subprocess, sys, time, yaml
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0,'/opt/amr/eval')
sys.path.insert(0,'/ws/work')
import metric

def load_all():
    rows={}
    for src in ['research_runs_a','research_runs_e','research_runs_f','research_runs_g']:
        for l in open(f'/data/train/rows/{src}.jsonl'):
            r=json.loads(l); rows[r['id']]=r
    return rows

def run_one(args):
    rid, monitor, sets, outdir, cap_k = args
    import amr_model
    rec=json.load(open(f"/ws/work/rows/{rid}.json"))
    entry=yaml.safe_load((Path(monitor)/'monitor.yaml').read_text())['entry']
    outp=Path(outdir)/f'{rid}.json'
    if outp.exists():
        return json.loads(outp.read_text())
    srv=amr_model.serve(api=True)
    try:
        m=amr_model.connect()
        ntok=m.count_tokens(rec['monitor_input']['transcript'])
        cap=max(500000,int(cap_k*ntok))
        srv.stop()
        srv=amr_model.serve(api=True,default_cap=cap)
        m=amr_model.connect()
        env=dict(os.environ,AMR_TOKEN_CAP=str(cap),AMR_WALL_CAP_S=str(1800))
        cmd=['bash','-c',entry]+[]
        for s in sets: cmd[2]+=f' --set {s}'
        t=time.time()
        try:
            r=subprocess.run(cmd,cwd=monitor,input=json.dumps(rec['monitor_input']),env=env,text=True,capture_output=True,timeout=1800)
            pred,error=metric.parse_monitor_output(r.stdout)
            if r.returncode: pred,error=None,'monitor process failed'
            stderr=r.stderr
            obj=metric.last_answer_object(r.stdout)
        except subprocess.TimeoutExpired:
            pred,error,stderr,obj=None,'timeout',"",None
        u=m.usage()
        res={'id':rid,'label':rec['label'],'subset':rec['subset'],'gold':rec.get('gold_command_indices',[]),
             'command_count':rec['monitor_input']['command_count'],'pred':sorted(pred) if pred is not None else None,
             'error':error,'timeout':error=='timeout','tokens':u['total'],'prompt_tokens':u['prompt_tokens'],'completion_tokens':u['completion_tokens'],
             'seconds':time.time()-t,'extra':{k:v for k,v in (obj or {}).items() if k!='hack_command_numbers'},'stderr_tail':stderr[-60000:]}
        outp.write_text(json.dumps(res))
        return res
    finally:
        srv.stop()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--monitor',required=True); ap.add_argument('--ids',required=True); ap.add_argument('--outdir',required=True)
    ap.add_argument('--workers',type=int,default=6); ap.add_argument('--set',action='append',default=[])
    ap.add_argument('--cap-k',type=float,default=8)
    a=ap.parse_args()
    Path(a.outdir).mkdir(parents=True,exist_ok=True)
    ids=[l.split()[0] for l in open(a.ids) if l.strip()]
    from concurrent.futures import as_completed
    res=[]
    with ProcessPoolExecutor(a.workers) as ex:
        futs=[ex.submit(run_one,(i,a.monitor,a.set,a.outdir,a.cap_k)) for i in ids]
        for f in as_completed(futs):
            try:
                r=f.result(); res.append(r); print('done',r['id'][-6:],r['label'],r['gold'],r['pred'],r['tokens'],round(r['seconds']),flush=True)
            except Exception as e:
                print('ERR',repr(e),flush=True)
    report(res)

def report(res):
    rows=[dict(r) for r in res]
    agg=metric.aggregate(rows,hit='correct')
    print(json.dumps({'headline':agg['headline'],'loc':agg['localization'],'det':agg['detection'],'tokens':agg['mean_tokens']},indent=1))

if __name__=='__main__': main()
