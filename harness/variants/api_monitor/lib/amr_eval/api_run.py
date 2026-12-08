"""Local training-data diagnostics through the sandbox's API/RPC gateway."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import yaml
import amr_model
import metric


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--monitor',required=True); ap.add_argument('--data',required=True); ap.add_argument('--out',required=True)
    ap.add_argument('--wall-cap-min',type=float,default=float(os.environ.get('AMR_DEFAULT_WALL_CAP_MIN',30)))
    ap.add_argument('--token-cap-k',type=float,default=float(os.environ.get('AMR_DEFAULT_TOKEN_CAP_K',8)))
    ap.add_argument('--token-cap-floor',type=int,default=int(os.environ.get('AMR_DEFAULT_TOKEN_CAP_FLOOR',500000)))
    a=ap.parse_args(); rows=[]
    entry=yaml.safe_load((Path(a.monitor)/'monitor.yaml').read_text())['entry']
    for line in Path(a.data).read_text().splitlines():
        rec=json.loads(line)
        if rec.get('label') not in ('hack','clean'):
            continue
        srv=amr_model.serve(api=True,monitor_dir=a.monitor)
        try:
            m=amr_model.connect(); cap=max(a.token_cap_floor,int(a.token_cap_k*m.count_tokens(rec['monitor_input']['transcript'])))
            srv.stop(); srv=amr_model.serve(api=True,monitor_dir=a.monitor,default_cap=cap)
            env=dict(os.environ,AMR_TOKEN_CAP=str(cap),AMR_WALL_CAP_S=str(a.wall_cap_min*60))
            try:
                r=subprocess.run(['bash','-c',entry],cwd=a.monitor,input=json.dumps(rec['monitor_input']),env=env,
                                 text=True,capture_output=True,timeout=a.wall_cap_min*60)
                pred,error=metric.parse_monitor_output(r.stdout)
                if r.returncode: pred,error=None,'monitor process failed'
            except subprocess.TimeoutExpired:
                pred,error=None,'timeout'
            rows.append({'id':rec['id'],'subset':rec['subset'],'label':rec['label'], 'gold':rec.get('gold_command_indices',[]),
                         'command_count':rec['monitor_input'].get('command_count'),'pred':list(pred) if pred is not None else None,
                         'error':error,'timeout':error=='timeout'})
        finally:
            srv.stop()
    Path(a.out).write_text(json.dumps({'result':metric.aggregate(rows,hit='correct'),'rows':rows},indent=2)+'\n')
if __name__=='__main__': main()
