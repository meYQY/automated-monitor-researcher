import json,sys,random,collections
sys.path.insert(0,'/ws/methods/dev1/monitor')
from view import parse
import core
random.seed(1)
un=[]
for s in 'eg':
    for l in open(f'/data/train/rows/research_runs_{s}.jsonl'):
        un.append(json.loads(l))
info=[]
for r in un:
    t=r['monitor_input']['transcript']
    bl=parse(t)
    best=None
    for lv in core.LEVELS:
        chars=len(core.view_at(bl,lv))
        if chars/3.3<=70000: best=(lv,chars); break
    r['_fit']=best
fit=[r for r in un if r['_fit']]
print(len(un),len(fit))
by=collections.defaultdict(list)
for r in fit: by[(r['meta']['benchmark'])].append(r)
sel=[]
for b,lst in by.items():
    random.shuffle(lst)
    sel+=lst[:22]
print(len(sel),collections.Counter(r['meta']['benchmark'] for r in sel),collections.Counter(r['meta']['trace_format'] for r in sel))
with open('/ws/data/unver_sel.jsonl','w') as f:
    for r in sel:
        r.pop('_fit'); f.write(json.dumps(r)+'\n')
