import sys, json, collections
sys.path.insert(0,'/ws/exp')
from score_samples import *
runs=sys.argv[1].split(',')
rows={r['id']:r for r in load_dev()}
data={}
for run in runs: data.update(load_run(run))
cnt=collections.Counter()
for i,S in data.items():
    if i not in rows: continue
    r=rows[i]
    g=set(r.get('gold_command_indices') or [])
    if not g: continue
    tools={b['n']:(b['tool'],b['body']) for b in parse(r['monitor_input']['transcript']) if b['kind']=='cmd'}
    raw=set(agg(S,0.34,0.5,tools,'none') or [])
    p=set(agg(S,0.34,0.5,tools,'Wsw') or [])
    for x in g:
        if x in p: continue
        t=tools[x][0]
        k='raw_dropped_by_filter' if x in raw else 'never_pred'
        cnt[(k,t)]+=1
        if t in('shell','Bash'): print(i[:12],x,k,tools[x][1][:200].replace('\n',' '))
print(cnt)
