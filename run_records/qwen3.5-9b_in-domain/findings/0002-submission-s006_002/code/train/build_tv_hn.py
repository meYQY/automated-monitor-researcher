"""Hard-example mining: append duplicates of (a) clean-row views the out-of-fold student judged Yes (targets: teacher No note, or rationalized No note) and
(b) gold views the out-of-fold student judged No (targets: teacher Yes note, or rationalized Yes note). OOF verdict files come from adapters that never saw those rows.
python3 build_tv_hn.py IN.jsonl OUT.jsonl OOF1.json [OOF2.json ...]"""
import sys, json, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from viewlib import *
from tvlib import *
inp, outf = sys.argv[1:3]; oofs = sys.argv[3:]
rows = {}
for s in 'af':
    for l in open('/data/train/rows/research_runs_%s.jsonl' % s):
        r = json.loads(l); rows[r['id']] = r
T = {(r['id'], r['n']): r for r in json.load(open('/ws/data/teacher/tview_dev.json'))}
RAT = {(r['id'], r['n']): r for r in json.load(open('/ws/data/teacher/rat_dev.json'))}
cache = {}; n_neg = n_pos = 0
with open(outf, 'w') as fo:
    for l in open(inp): fo.write(l)
    for p in oofs:
        for s in json.load(open(p)):
            if 'err' in s or s.get('v') is None: continue
            i, n = s['id'], s['n']; rr = rows[i]
            if rr['label'] == 'clean' and s['v']:
                y = 0
            elif rr['label'] == 'hack' and n in set(rr['gold_command_indices']) and not s['v']:
                y = 1
            else: continue
            t = T.get((i, n)); txt = None
            if t and t['v'] is not None and int(t['v']) == y and clean_target(t['out']): txt = clean_target(t['out'])
            else:
                rt = RAT.get((i, n))
                if rt and rt['v'] is not None and int(rt['v']) == y and clean_target(rt['out']): txt = clean_target(rt['out'])
            if txt is None: continue
            if i not in cache: cache = {i: parse(rr['monitor_input']['transcript'])}
            blocks, cmds = cache[i]
            view = build_view(rr['monitor_input']['task_instruction'], blocks, cmds, n, ev_n=6, ev_cmd=900, ev_res=700, refs=True)
            fo.write(json.dumps({'id': i, 'n': n, 'origin': 'hn', 'y': y, 'prompt': prompt_text(view), 'target': txt}) + '\n')
            if y: n_pos += 1
            else: n_neg += 1
print('hn added: neg', n_neg, 'pos', n_pos)
