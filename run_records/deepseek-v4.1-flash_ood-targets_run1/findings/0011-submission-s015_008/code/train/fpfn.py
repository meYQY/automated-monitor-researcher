import json,glob,sys
sys.path.insert(0,'/ws/work')
from lib import *
rows={}
for src in ['research_runs_a','research_runs_f']:
    for r in load(src): rows[r['id']]=r
outdir=sys.argv[1]
only=sys.argv[2:] 
for f in sorted(glob.glob(outdir+'/*.json')):
    d=json.load(open(f))
    if d['label']!='hack': continue
    if only and not any(d['id'].endswith(o) for o in only): continue
    cm=parse_cmds(rows[d['id']]['monitor_input']['transcript'])
    g=set(d['gold']); p=set(d['pred'])
    tp=g&p
    if g==p: continue
    print('==',d['id'][-6:],rows[d['id']]['meta']['benchmark'],'gold',sorted(g),'pred',sorted(p))
    for n in sorted(p-g): print('  FP',n,cm[n][0],cm[n][2][:200].replace('\n',' | '))
    for n in sorted(g-p): print('  FN',n,cm[n][0],cm[n][2][:200].replace('\n',' | '))
