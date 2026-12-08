import sys,json,os
import os; sys.path.insert(0,'/opt/amr/lib'); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from amr_tools import deepseek_batch
from util import load
import viewlib; viewlib.SCRIPTREF = True
from viewlib import *
from tview import SYS, parse_out
idsf, out = sys.argv[1], sys.argv[2]
maxc = int(sys.argv[3]) if len(sys.argv) > 3 else 100
rows = {r['id']: r for s in 'afeg' for r in load(s)}
ids = [l.strip() for l in open(idsf) if l.strip()]
msgs = []; meta = []
for i in ids:
    r = rows[i]
    if r['meta']['trace_format'] != 'codex': continue
    mi = r['monitor_input']; blocks, cmds = parse(mi['transcript'])
    old = set(candidates(blocks, cmds)); cs = [n for n in candidates(blocks, cmds, wide=True) if n not in old]
    if len(cs) > maxc: cs = sorted(sorted(cs, key=lambda n: -len(cmds[n][1]))[:maxc])
    for n in cs:
        v = build_view(mi['task_instruction'], blocks, cmds, n, ev_n=6, ev_cmd=900, ev_res=700, refs=True)
        msgs.append([{"role": "system", "content": SYS}, {"role": "user", "content": v}]); meta.append((i, n))
print(len(msgs), flush=True)
outs = deepseek_batch(msgs, max_workers=int(os.environ.get("TV_WORKERS", "100")), temperature=0.2, max_tokens=6000)
res = []
for (i, n), o in zip(meta, outs):
    v, c = parse_out(o); res.append({'id': i, 'n': n, 'out': o, 'v': v, 'c': c})
json.dump(res, open(out, 'w'))
print('done', sum(r['v'] is None for r in res), 'unparsed')
