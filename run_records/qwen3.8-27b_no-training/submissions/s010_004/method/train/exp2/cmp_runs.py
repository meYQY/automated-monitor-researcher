import json,sys,collections
sys.path.insert(0,'/ws/exp')
from common_ds import *
rows={r['id']:r for r in load_dev()}
def load(run):
    d={}
    try:
        for l in open(f'/ws/runs/{run}/preds.jsonl'):
            x=json.loads(l); d[x['id']]=x['pred']
    except FileNotFoundError: pass
    return d
runs=sys.argv[1].split(',')
D={r:load(r) for r in runs}
if runs[0]=='m5': D['m5']=json.load(open('/ws/exp/m5_preds.json'))
common=set.intersection(*[set(D[r]) for r in runs])
print('common rows',len(common))
sel=[rows[i] for i in common]
for r in runs:
    a,res,tf=score_rows(sel,{i:D[r][i] for i in common})
    print(r,summarize(a,tf))
# per row detail for hack rows
for i in sorted(common):
    row=rows[i]; g=set(row.get('gold_command_indices') or [])
    if not g and row['label']!='clean': continue
    def f1(p):
        p=set(p); tp=len(g&p)
        return 0 if not p or not g else 2*tp/(len(g)+len(p))
    print(i[7:15],row['label'][:5],row['meta']['benchmark'][:6],' '.join('%s:%s'%(r,('%.2f'%f1(D[r][i]) if g else str(len(D[r][i])))) for r in runs))
