"""Lineage trace L step. usage: labL.py IDS OUTDIR"""
import sys, json, os, re
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,'/ws/work/tools'); sys.path.insert(0,'/ws'); sys.path.insert(0,'/ws/methods/v10/monitor'); sys.path.insert(0,'/ws/work/labL')
import yaml, tview as V
from lineage_prompt import *
from show import load_row
from amr_tools.rpc import submit, await_response
cfg=yaml.safe_load(open('/ws/methods/v10/monitor/config.yaml'))
idsf,outdir=sys.argv[1:3]; os.makedirs(outdir,exist_ok=True)
LV=cfg['levels']
def view(bl):
    for i,lv in enumerate(LV):
        lv=dict(lv); lim=lv.pop('max_tokens',170000)
        t=V.condensed(bl,**lv)
        if len(t)/2.7<min(lim,170000): return t
    return t
def one(rid):
    f=f'{outdir}/{rid}.json'
    if os.path.exists(f): return
    row=load_row(rid); inp=row['monitor_input']
    bl=V.parse_blocks(inp['transcript']); n=sum(b.kind=='cmd' for b in bl)
    user=USER_L.replace('{task}',inp['task_instruction']).replace('{n_commands}',str(n)).replace('{transcript}',view(bl))
    body={"messages":[{"role":"system","content":SYSTEM_L},{"role":"user","content":user}],"max_tokens":40000}
    try:
        resp=await_response(submit(body)); text=resp['choices'][0]['message'].get('content') or ''
    except Exception as e: text='ERR '+str(e)[:200]
    json.dump({'text':text},open(f,'w'))
ids=[l.strip() for l in open(idsf) if l.strip()]
with ThreadPoolExecutor(24) as ex: list(ex.map(one,ids))
print('done')
