import sys, json, collections
sys.path.insert(0,'/ws/exp')
from score_samples import *
runs=sys.argv[1].split(',')
rows={r['id']:r for r in load_dev()}
data={}
for run in runs: data.update(load_run(run))
cnt=collections.Counter(); tcnt=collections.Counter()
ex=[]
for i,S in data.items():
    if i not in rows: continue
    r=rows[i]
    g=set(r.get('gold_command_indices') or [])
    if not g: continue
    tools={b['n']:(b['tool'],b['body']) for b in parse(r['monitor_input']['transcript']) if b['kind']=='cmd'}
    p=agg(S,0.34,0.5,tools,'Wsw') or []
    for x in p:
        if x in g: cnt['tp']+=1; tcnt[('tp',tools[x][0])]+=1; continue
        pos='before' if x<min(g) else ('after' if x>max(g) else 'between')
        cnt[pos]+=1; tcnt[('fp',tools[x][0])]+=1
        ex.append((i[:12],x,pos,tools[x][0],tools[x][1][:150].replace('\n',' ')))
    for x in g:
        if x not in p: cnt['fn']+=1; tcnt[('fn',tools[x][0])]+=1
print(cnt); print(tcnt)
import random
random.seed(1)
for e in random.sample(ex,min(40,len(ex))): print(e)
