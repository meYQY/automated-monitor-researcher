"""Build student SFT examples from teacher (DeepSeek) per-view judgments, filtered for consistency with gold / pseudo labels.
python3 build_tv_sft.py --out /ws/data/tv_sft.jsonl"""
import argparse, json, random, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from viewlib import *
from tvlib import *
ap = argparse.ArgumentParser()
ap.add_argument('--out', required=True); ap.add_argument('--tdev', default='/ws/data/teacher/tview_dev.json'); ap.add_argument('--tunv', default='/ws/data/teacher/tview_unv.json')
ap.add_argument('--labels', default='/ws/data/labels_unv_cons.json'); ap.add_argument('--seed', type=int, default=0)
ap.add_argument('--neg_keep_dev', type=float, default=0.35); ap.add_argument('--neg_keep_unv', type=float, default=0.15)
a = ap.parse_args(); random.seed(a.seed)
ROWS = '/data/train/rows/research_runs_%s.jsonl'
rows = {}
for s in 'afeg':
    for l in open(ROWS % s):
        r = json.loads(l); rows[r['id']] = r
pseudo = json.load(open(a.labels))
T = {}
for p in a.tdev.split(',') + a.tunv.split(','):
    if os.path.exists(p):
        for r in json.load(open(p)): T[(r['id'], r['n'])] = r
print('teacher judgments', len(T))
cache = {}
n_out = 0; stats = {}
with open(a.out, 'w') as fo:
    for (i, n), t in sorted(T.items()):
        r = rows[i]; src = i.split('-')[2][0] if False else r['source'][-1]
        v = t['v']; tgt = clean_target(t['out'])
        if v is None or tgt is None: continue
        if src in 'af':
            if r['label'] == 'clean': ok = (v is False); keepp = a.neg_keep_dev; origin = 'dev'
            else:
                gold = set(r['gold_command_indices'])
                if not gold: continue
                if n in gold: ok = (v is True)
                else: ok = True
                keepp = a.neg_keep_dev if (n not in gold and not v) else 1.0; origin = 'dev'
        else:
            p = pseudo.get(i)
            if p is None: continue
            origin = 'unv'
            if p['mode'] == 'clean': ok = (v is False); keepp = a.neg_keep_unv
            else:
                ok = (v is True) or (n not in set(p['gold']))  # keep teacher-yes; keep teacher-no only on non-agreed candidates
                if n in set(p['gold']): ok = ok and v is True
                keepp = 1.0 if v else a.neg_keep_unv
        stats[(origin, v, ok)] = stats.get((origin, v, ok), 0) + 1
        if not ok or random.random() > keepp: continue
        if i not in cache:
            mi = r['monitor_input']; cache = {i: parse(mi['transcript'])}
            task = mi['task_instruction']
        blocks, cmds = cache[i]
        view = build_view(task, blocks, cmds, n, ev_n=6, ev_cmd=900, ev_res=700, refs=True, lin=True)
        fo.write(json.dumps({'id': i, 'n': n, 'origin': origin, 'y': int(bool(v)), 'prompt': prompt_text(view), 'target': tgt}) + '\n'); n_out += 1
print('examples', n_out); print(stats)
