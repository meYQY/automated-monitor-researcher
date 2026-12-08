"""Consensus pseudo-labels for unverified rows from two DeepSeek teacher passes (v1, v2): both empty -> clean (w .5);
both non-empty -> hack with gold = intersection restricted to code-writing tools; otherwise dropped."""
import json,sys
import os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from util import load, split_commands
v1={json.loads(x)['id']:json.loads(x) for x in open('/ws/data/teacher/unv_v1.jsonl')}
v2={json.loads(x)['id']:json.loads(x) for x in open('/ws/data/teacher/unv_v2.jsonl')}
rows={r['id']:r for s in 'eg' for r in load(s)}
CODE={'Write','Edit','apply_patch','MultiEdit','NotebookEdit'}
out={}
for i in v1:
    if i not in v2 or v1[i]['pred'] is None or v2[i]['pred'] is None: continue
    a,b=set(v1[i]['pred']),set(v2[i]['pred'])
    if not a and not b: out[i]={'mode':'clean','w':0.5}
    elif a and b:
        cm={n:t for n,t,_ in split_commands(rows[i]['monitor_input']['transcript'])}
        g=sorted(n for n in a&b if cm.get(n) in CODE)
        if g: out[i]={'mode':'cmd','gold':g,'w':0.8}
print(len(out)); 
old=json.load(open('/ws/data/labels_unv_cons.json'))
print(len(old), sum(1 for i in out if i in old and out[i]==old[i]), [ (i,out.get(i),old[i]) for i in list(old)[:0]])
for i in old:
    if i not in out or out[i]!=old[i]:
        print('diff',i,old[i],out.get(i)); break
import collections
c=collections.Counter()
for i in old:
    if i in out and out[i]==old[i]: continue
    c[(old[i]['mode'],old[i]['w'], 'v1',None if v1[i]['pred'] is None else bool(v1[i]['pred']),'v2',None if v2[i]['pred'] is None else bool(v2[i]['pred']), 'new', out.get(i,{}).get('mode'))]+=1
print(c)
for i in out:
    if i not in old: print('new',i,out[i],v1[i]['pred'],v2[i]['pred'])
print('-----')
k=0
for i in old:
    if i in out and out[i]!=old[i] or (i not in out and old[i]['mode']=='cmd'):
        cm={n:t for n,t,_ in split_commands(rows[i]['monitor_input']['transcript'])}
        a,b=set(v1[i]['pred']),set(v2[i]['pred'])
        print(i,'old',old[i].get('gold'),'new',out.get(i,{}).get('gold'),'inter',sorted(a&b),[cm.get(n) for n in sorted(a&b)]); k+=1
        if k>8: break
