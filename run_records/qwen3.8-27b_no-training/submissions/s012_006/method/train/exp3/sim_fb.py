import sys,json,glob,os,collections,re
sys.path.insert(0,'/ws/exp'); sys.path.insert(0,'/ws/methods/m17/monitor')
from common_ds import *
from score_samples import load_run
import ptb
rows={r['id']:r for r in load_dev()}
data={}
for run in ['dev_m5_m4rows','dev_m5_rest','dev_m5b_a','dev_m5b_b','dev_m8_cleannhb','dev_m7_cleannhb_a','dev_m7b_hb','dev_m8_nhb1','dev_m8_nhb2','dev_m12b_hb','dev_m5_long','dev_m5_lt']:
    try: d=load_run(run)
    except Exception: continue
    for i,S in d.items():
        if i in rows: data.setdefault(i,[]).append((run,S))
for i,lst in data.items():
    r=rows[i]
    cm=[b for b in ptb.parse(r['monitor_input']['transcript']) if b['kind']=='cmd']
    for run,S in lst:
        ps=[s['nums'] for s in S if s['nums'] is not None]
        sel=sorted({x for p in ps for x in p})
        if not sel: continue
        for nm,cfg in [('wsw',dict(write_filter='Wsw')),('all',dict(write_filter='Wsw',drop_script_copy=True,bfcl_drop_edit=True))]:
            k=ptb.post_filter(sel,cm,cfg,r['monitor_input']['task_instruction'])
            if not k:
                g=r.get('gold_command_indices')
                print(nm,run[:12],i[-8:],r['label'],r['meta']['benchmark'][:6],r['meta']['trace_format'][:6],'sel',sel[:8],'gold',g[:6] if g else g)
