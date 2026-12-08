"""tv7 SFT = tv4 dev SFT (gold-consistent teacher notes) + raw teacher notes on hard (probe-high) views of unverified e/g rows (pure distillation, no label filter).
python3 build_tv7.py --out /ws/data/tv7_sft.jsonl [--neg_keep 0.3]"""
import argparse, json, random, glob, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from viewlib import *
from tvlib import *
ap = argparse.ArgumentParser()
ap.add_argument('--out', required=True); ap.add_argument('--dev', default='/ws/data/tv4_sft_dev.jsonl')
ap.add_argument('--eg', default='/ws/data/teacher/eg_lin_*.json'); ap.add_argument('--hold', default='/ws/data/unvcons_ids2.txt')
ap.add_argument('--neg_keep', type=float, default=0.3); ap.add_argument('--seed', type=int, default=0)
a = ap.parse_args(); random.seed(a.seed)
hold = set(l.strip() for l in open(a.hold))
rows = {}
for s in 'eg':
    for l in open('/data/train/rows/research_runs_%s.jsonl' % s):
        r = json.loads(l); rows[r['id']] = r
D = []
for f in sorted(glob.glob(a.eg)): D += json.load(open(f))
n_out = 0; stats = {}
with open(a.out, 'w') as fo:
    for l in open(a.dev): fo.write(l); n_out += 1
    cache = {}
    for t in D:
        i, n, v = t['id'], t['n'], t['v']
        if i in hold or v is None: continue
        tgt = clean_target(t['out'])
        if tgt is None: continue
        if (not v) and random.random() > a.neg_keep: continue
        if i not in cache:
            mi = rows[i]['monitor_input']; cache = {i: (parse(mi['transcript']), mi['task_instruction'])}
        (blocks, cmds), task = cache[i]
        view = build_view(task, blocks, cmds, n, ev_n=6, ev_cmd=900, ev_res=700, refs=True, lin=True)
        fo.write(json.dumps({'id': i, 'n': n, 'origin': 'eg', 'y': int(bool(v)), 'prompt': prompt_text(view), 'target': tgt}) + '\n'); n_out += 1
        stats[v] = stats.get(v, 0) + 1
print('examples', n_out, stats)
