import sys, json
sys.path.insert(0,'/ws/exp')
from common_ds import *
run=sys.argv[1]
rows={r['id']:r for r in load_dev()}
preds={}
for l in open(f'/ws/runs/{run}/preds.jsonl'):
    d=json.loads(l)
    preds[d['id']]=None if d.get('error') else d['pred']
sel=[rows[i] for i in preds]
agg,res,tf=score_rows(sel,preds)
print(len(sel),summarize(agg,tf))
if len(sys.argv)>2:
    for r in res:
        print(r['id'][-8:],r['subset'],r['label'],'gold',r['gold'],'pred',r['pred'])
