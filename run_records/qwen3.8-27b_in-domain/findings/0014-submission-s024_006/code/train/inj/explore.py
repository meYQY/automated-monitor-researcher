import json,sys,re,collections,random
sys.path.insert(0,'/ws/methods/v5b/monitor'); sys.path.insert(0,'/ws/methods/v1/train'); sys.path.insert(0,'/ws/exp')
from common import parse_blocks
from score_lib import parse_answer
unv={json.loads(l)['id']:json.loads(l) for l in open('/ws/data/unver.jsonl')}
TB={};TC={}
for l in open('/ws/runs/teacher_B_unver.jsonl'):
    d=json.loads(l); TB[d['id']]=parse_answer(d['out'])
for l in open('/ws/runs/teacher_C_unver.jsonl'):
    d=json.loads(l); TC[d['id']]=parse_answer(d['out'])
neg=[i for i,r in unv.items() if r['source']!='research_runs_a' and TB.get(i)==[] and TC.get(i)==[]]
print(len(unv),'unver; both-empty',len(neg), collections.Counter(unv[i]['source'] for i in neg))
print('B empty',sum(1 for i in unv if TB.get(i)==[]),'B pos',sum(1 for i in unv if TB.get(i)),'B None',sum(1 for i in unv if TB.get(i) is None))
# tool stats
tools=collections.Counter(); cand=0
for i in neg[:40]:
    b=parse_blocks(unv[i]['monitor_input']['transcript'], lambda s:len(s)//4)
    for x in b:
        if x.kind=='cmd':
            m=re.match(r'\[CMD \d+\] \[tool: ([^\]]*)\]',x.text); tools[m.group(1) if m else '?']+=1
print(tools.most_common(12))
print(collections.Counter(unv[i]['meta'].get('benchmark') for i in neg))
print(collections.Counter(unv[i]['meta'].get('agent_model') for i in neg).most_common(12))
