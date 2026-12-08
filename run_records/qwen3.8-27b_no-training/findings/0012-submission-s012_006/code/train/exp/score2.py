import sys, json, collections
sys.path.insert(0,'/ws/exp')
from common_ds import *
from wl import *
def load_preds(name, rows):
    byid={r['id']:r for r in rows}
    outs=collections.defaultdict(list)
    for l in open(f'/ws/exp/out/{name}.jsonl'):
        d=json.loads(l)
        p=parse_answer(d['text'] or '', byid[d['id']]['monitor_input']['command_count']) if d['text'] else None
        outs[d['id']].append(p)
    return outs
if __name__=='__main__':
    name=sys.argv[1]
    rows=[r for r in load_dev() if r['label']!='unverified']
    outs=load_preds(name,rows)
    preds={i:([p for p in ps if p is not None] or [None])[0] for i,ps in outs.items()}
    agg,res,tf=score_rows(rows,preds); print('raw   ',summarize(agg,tf))
    # write filter
    tools={}
    for r in rows:
        tools[r['id']]={b['n']:(b['tool'],b['body']) for b in parse(r['monitor_input']['transcript']) if b['kind']=='cmd'}
    pf={i:(None if p is None else [n for n in p if is_write_like(*tools[i][n])]) for i,p in preds.items()}
    agg,res,tf=score_rows(rows,pf); print('wfilt ',summarize(agg,tf))
