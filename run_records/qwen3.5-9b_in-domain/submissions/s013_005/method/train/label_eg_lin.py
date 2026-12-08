"""DeepSeek lineage-teacher labels on selected e/g candidate views (same prompt/view as the dev teacher run_tview_l.py).
usage: python3 label_eg_lin.py SEL_JSON OUT_PREFIX [chunk]"""
import sys,json,os
sys.path.insert(0,'/ws/methods/tv4/train'); sys.path.insert(0,'/opt/amr/lib'); sys.path.insert(0,'/ws/work'); sys.path.insert(0,'/ws/work2')
from amr_tools import deepseek_batch
from util import load
from viewlib import *
from tview import SYS, parse_out
sel=json.load(open(sys.argv[1]))['sel']; outp=sys.argv[2]; chunk=int(sys.argv[3]) if len(sys.argv)>3 else 1000
rows = {r['id']: r for s in 'eg' for r in load(s)}
by={}
for i,n in sel: by.setdefault(i,[]).append(int(n))
items=[]
for i in sorted(by):
    r=rows[i]; mi=r['monitor_input']; blocks,cmds=parse(mi['transcript'])
    for n in sorted(by[i]):
        v=build_view(mi['task_instruction'],blocks,cmds,n,ev_n=6,ev_cmd=900,ev_res=700,refs=True,lin=True)
        items.append((i,n,v))
print(len(items),'views',flush=True)
rng=list(range(0,len(items),chunk))
if os.environ.get('REVERSE'): rng=rng[::-1]
if os.environ.get('ORDER'): rng=[rng[int(x)] for x in os.environ['ORDER'].split(',') if int(x)<len(rng)]
for c in rng:
    fn=f'{outp}_{c//chunk:03d}.json'
    if os.path.exists(fn): continue
    part=items[c:c+chunk]
    msgs=[[{"role":"system","content":SYS},{"role":"user","content":v}] for _,_,v in part]
    outs=deepseek_batch(msgs,max_workers=int(os.environ.get("TV_WORKERS","64")),temperature=0.2,max_tokens=6000)
    res=[]
    for (i,n,_),o in zip(part,outs):
        v,cf=parse_out(o); res.append({'id':i,'n':n,'out':o,'v':v,'c':cf})
    json.dump(res,open(fn,'w')); print('chunk',c//chunk,'done; unparsed',sum(r['v'] is None for r in res),flush=True)
