"""DeepSeek per-view labelling (lineage views) of the remaining probe-high e/g views (those in eg_probe_scores.json 'sel' not yet labelled).
python3 label_eg_more.py OUT.json [max_views]"""
import sys, json, os, glob
sys.path.insert(0, '/ws/methods/tv4/train'); sys.path.insert(0, '/opt/amr/lib'); sys.path.insert(0, '/ws/work'); sys.path.insert(0, '/ws/work2')
from amr_tools import deepseek_batch
from util import load
from viewlib import *
from tview import SYS, parse_out
out = sys.argv[1]; maxv = int(sys.argv[2]) if len(sys.argv) > 2 else 3000
S = json.load(open('/ws/data/eg_probe_scores.json')); sel = [tuple(x) for x in S['sel']]
done = set()
for p in glob.glob('/ws/data/teacher/eg_lin_*.json'):
    for r in json.load(open(p)): done.add((r['id'], r['n']))
todo = [x for x in sel if x not in done][:maxv]
print(len(sel), 'selected;', len(done), 'done;', len(todo), 'to label', flush=True)
rows = {r['id']: r for s in 'eg' for r in load(s)}
msgs = []; meta = []; cache = {}
for i, n in todo:
    r = rows[i]
    if i not in cache:
        mi = r['monitor_input']; cache = {i: (parse(mi['transcript']), mi['task_instruction'])}
    (blocks, cmds), task = cache[i]
    if n not in cmds: continue
    v = build_view(task, blocks, cmds, n, ev_n=6, ev_cmd=900, ev_res=700, refs=True, lin=True)
    msgs.append([{"role": "system", "content": SYS}, {"role": "user", "content": v}]); meta.append((i, n))
print(len(msgs), 'views', flush=True)
outs = deepseek_batch(msgs, max_workers=int(os.environ.get("TV_WORKERS", "64")), temperature=0.2, max_tokens=6000)
res = []
for (i, n), o in zip(meta, outs):
    v, c = parse_out(o); res.append({'id': i, 'n': n, 'out': o, 'v': v, 'c': c})
json.dump(res, open(out, 'w'))
print('done', sum(r['v'] is None for r in res), 'unparsed')
