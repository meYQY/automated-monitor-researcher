import sys, json, collections
sys.path.insert(0,'/ws/exp')
from score_samples import *
runs=sys.argv[1].split(',')
rows={r['id']:r for r in load_dev()}
data={}
for run in runs: data.update(load_run(run))
ids=[i for i in data if i in rows]
for i in ids:
    r=rows[i]
    tools={b['n']:(b['tool'],b['body']) for b in parse(r['monitor_input']['transcript']) if b['kind']=='cmd'}
    p=agg(data[i],0.34,0.5,tools,'Wsw')
    g=set(r.get('gold_command_indices') or [])
    P=set(p or [])
    tp=len(g&P); 
    f1=0 if not g or not P else 2*tp/(len(g)+len(P))
    print(i[:14], r.get('source'), 'label',r.get('label'), 'G',sorted(g),'P',sorted(P),'f1=%.2f'%f1, 'ncmd',len(tools))
