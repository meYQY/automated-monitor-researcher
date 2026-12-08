import sys,json,os
sys.path.insert(0,'/ws/methods/tv4/train'); sys.path.insert(0,'/opt/amr/lib'); sys.path.insert(0,'/ws/work'); sys.path.insert(0,'/ws/work2')
from amr_tools import deepseek_batch
from util import load
import viewlib as VL
from viewlib import *
from tview import SYS, parse_out
idsf, out = sys.argv[1], sys.argv[2]
maxc = int(sys.argv[3]) if len(sys.argv) > 3 else 100
dry = len(sys.argv) > 4 and sys.argv[4] == 'dry'
rows = {r['id']: r for s in 'afeg' for r in load(s)}
ids = [l.strip() for l in open(idsf) if l.strip()]
msgs = []; meta = []; tot = 0
for i in ids:
    r = rows[i]; mi = r['monitor_input']; blocks, cmds = parse(mi['transcript'])
    cs = candidates(blocks, cmds, wide=r['meta']['trace_format'] == 'codex')
    if len(cs) > maxc: cs = sorted(sorted(cs, key=lambda n: -len(cmds[n][1]))[:maxc])
    for n in cs:
        v = build_view(mi['task_instruction'], blocks, cmds, n, ev_n=6, ev_cmd=900, ev_res=700, refs=True, lin=True)
        tot += len(v)
        msgs.append([{"role": "system", "content": SYS}, {"role": "user", "content": v}]); meta.append((i, n))
print(len(msgs), 'views; mean chars', tot // max(1, len(msgs)), flush=True)
if dry: sys.exit()
outs = deepseek_batch(msgs, max_workers=int(os.environ.get("TV_WORKERS", "64")), temperature=0.2, max_tokens=6000)
res = []
for (i, n), o in zip(meta, outs):
    v, c = parse_out(o); res.append({'id': i, 'n': n, 'out': o, 'v': v, 'c': c})
json.dump(res, open(out, 'w'))
print('done', sum(r['v'] is None for r in res), 'unparsed')
