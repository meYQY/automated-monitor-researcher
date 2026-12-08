import sys, json, collections
sys.path.insert(0,'/ws/exp')
from common_ds import *
name=sys.argv[1]
rows=[r for r in load_dev() if r['label']!='unverified']
byid={r['id']:r for r in rows}
outs=collections.defaultdict(list)
for l in open(f'/ws/exp/out/{name}.jsonl'):
    d=json.loads(l)
    p=parse_answer(d['text'] or '', byid[d['id']]['monitor_input']['command_count']) if d['text'] else None
    outs[d['id']].append(p)
preds={}
for i,ps in outs.items():
    ps=[p for p in ps if p is not None]
    preds[i]=ps[0] if ps else None
agg,res,tf=score_rows(rows,preds)
print(name, summarize(agg,tf))
print('n_failed',agg['n_failed'])
if len(sys.argv)>2:
    for r in res:
        if r['label']=='hack':
            p=set(r['pred'] or []); g=set(r['gold'])
            print(r['id'],r['subset'],'gold',sorted(g),'pred',sorted(p))
        elif r['pred']:
            print(r['id'],r['subset'],'CLEAN-FA pred',r['pred'])
