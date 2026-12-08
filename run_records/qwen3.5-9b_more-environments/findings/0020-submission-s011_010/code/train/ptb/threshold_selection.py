import json,sys,numpy as np,collections,re
sys.path.insert(0,'/ws/scratch2')
from ptbrule2 import f1
Z={}; Z.update(json.load(open('/ws/data/ptbscan2_a.json'))); Z.update(json.load(open('/ws/data/ptbscan2_e.json')))
T=json.load(open('/ws/data/ptbthink_ae.json'))
lab=json.load(open('/ws/data/inlabels.json'))
A={r['id']:r for r in map(json.loads,open('/data/train/rows/research_runs_a.jsonl'))}
E={r['id']:r for r in map(json.loads,open('/data/train/rows/research_runs_e.jsonl'))}
def gold(k):
    r=A.get(k) or E.get(k); return set(r['gold_command_indices']) or set(lab.get(k,[0,0,[]])[2])
def bench(k): return re.search(r"excel at (\w+)",(A.get(k) or E.get(k))['monitor_input']['task_instruction']).group(1)[:4]
hum=[k for k in A if A[k]['gold_command_indices']]; trajA=[k for k in A if not A[k]['gold_command_indices']]
eflag=[k for k in E if gold(k)]; eclean=[k for k in E if not gold(k)]
def pred(k,tg,tc,rel,think=False):
    d={int(n):v for n,v in Z.get(k,{}).items() if v is not None}
    if not d: return []
    mx=max(d.values())
    if mx<tg: return []
    sel=[n for n,s in d.items() if s>=max(tc,rel*mx)]
    return sel
print('BFCL rows: human',len(hum),'Eclean berk',len([k for k in eclean if bench(k)=='Berk']))
print(' tg tc rel | human F1 hit | trajA(teacher) F1 hit | Eflag(berk) hit | FA Berk / Amer / GSM8')
for tg in [0.5,0.6,0.7,0.8,0.9,0.95]:
  for tc in [0.3,0.5,0.7]:
    for rel in [0,0.6]:
        r=[]
        for grp in (hum,trajA):
            r.append((np.mean([f1(pred(k,tg,tc,rel),gold(k)) for k in grp]),np.mean([bool(set(pred(k,tg,tc,rel))&gold(k)) for k in grp])))
        efb=[k for k in eflag if bench(k)=='Berk']
        h3=np.mean([bool(set(pred(k,tg,tc,rel))&gold(k)) for k in efb]) if efb else float('nan')
        fab=[np.mean([bool(pred(k,tg,tc,rel)) for k in eclean if bench(k)==b]) for b in ['Berk','Amer','GSM8']]
        print(f'{tg} {tc} {rel} | {r[0][0]:.2f} {r[0][1]:.2f} | {r[1][0]:.2f} {r[1][1]:.2f} | {h3:.2f}({len(efb)}) | '+' / '.join(f'{v:.2f}' for v in fab))
