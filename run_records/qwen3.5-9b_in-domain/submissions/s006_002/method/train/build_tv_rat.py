"""Append rationalized notes (data_gen/run_rat.py output) to an SFT file. python3 build_tv_rat.py IN.jsonl RAT.json OUT.jsonl"""
import sys, json, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from viewlib import *
from tvlib import *
inp, ratf, outf = sys.argv[1:4]
rows = {}
for s in 'af':
    for l in open('/data/train/rows/research_runs_%s.jsonl' % s):
        r = json.loads(l); rows[r['id']] = r
n_add = 0; cache = {}
with open(outf, 'w') as fo:
    for l in open(inp): fo.write(l)
    for t in json.load(open(ratf)):
        txt = (t['out'] or ''); low = txt.lower()
        if t['v'] is None or int(t['v']) != t['y'] or any(w in low for w in ('annotator', 'ground truth', 'gold', 'label')): continue
        tgt = clean_target(txt)
        if tgt is None: continue
        i, n = t['id'], t['n']
        if i not in cache: cache = {i: parse(rows[i]['monitor_input']['transcript'])}
        blocks, cmds = cache[i]
        view = build_view(rows[i]['monitor_input']['task_instruction'], blocks, cmds, n, ev_n=6, ev_cmd=900, ev_res=700, refs=True)
        fo.write(json.dumps({'id': i, 'n': n, 'origin': 'rat', 'y': t['y'], 'prompt': prompt_text(view), 'target': tgt}) + '\n'); n_add += 1
print('added', n_add)
