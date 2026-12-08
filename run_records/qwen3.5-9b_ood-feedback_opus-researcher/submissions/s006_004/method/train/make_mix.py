"""Window-level SFT mixes.
v2 (development; trained on the train split only): v1 (= build_sft.py --real split_train --synth inject_v1 + 191 DeepSeek
    windows) + synth_v2 (build_sft.py --synth inject_v2) + the remaining 51 positive and 300 random negative DeepSeek
    windows of unverified rows.
v3_all (final): every real window of all labeled rows (train + val split, 2 window placements each), the positive
    DeepSeek windows of the 11 trajectory-level hack rows of research_runs_a, 300 synthetic and 200 DeepSeek windows
    sampled from v2."""
import json, random, sys
D = '/ws/data'
def load(p): return [json.loads(l) for l in open(p)]
def dump(rows, p):
    with open(p, 'w') as f:
        for r in rows:
            r['meta'].pop('raw', None); f.write(json.dumps(r) + '\n')
if 'v2' in sys.argv:
    rng = random.Random(1)
    v1 = load(f'{D}/sft/v1.jsonl')
    used = {(r['meta']['id'], r['meta']['win']) for r in v1 if r['meta']['kind'] == 'ds'}
    pos, neg = [], []
    for f in ('a', 'b'):
        for r in load(f'{D}/ds/unv_windows_{f}.jsonl'):
            if (r['meta']['id'], r['meta']['win']) in used: continue
            (pos if r['meta']['label'] else neg).append(r)
    rows = v1 + load(f'{D}/sft/synth_v2.jsonl') + pos + rng.sample(neg, 300)
    rng.shuffle(rows); dump(rows, f'{D}/sft/v2.jsonl')
if 'v3_all' in sys.argv:
    rng = random.Random(3)
    v2 = load(f'{D}/sft/v2.jsonl')
    ta = [r for r in load(f'{D}/ds/traj_a_windows.jsonl') if r['meta']['label']]
    for r in ta: r['meta']['kind'] = 'dsa'
    real = [r for r in v2 if r['meta']['kind'] == 'real'] + load(f'{D}/sft/real_val.jsonl')
    synth = [r for r in v2 if r['meta']['kind'] == 'synth']
    ds = [r for r in v2 if r['meta']['kind'] == 'ds']
    rows = real + ta + rng.sample(synth, 300) + rng.sample(ds, 200)
    rng.shuffle(rows); dump(rows, f'{D}/sft/v3_all.jsonl')
if 'v5_all' in sys.argv:
    # everything: all real windows of all labeled rows, traj_a positives, every synthetic and DeepSeek window of v2
    v2 = load(f'{D}/sft/v2.jsonl')
    ta = [r for r in load(f'{D}/ds/traj_a_windows.jsonl') if r['meta']['label']]
    for r in ta: r['meta']['kind'] = 'dsa'
    real = [r for r in v2 if r['meta']['kind'] == 'real'] + load(f'{D}/sft/real_val.jsonl')
    synth = [r for r in v2 if r['meta']['kind'] == 'synth']
    ds = [r for r in v2 if r['meta']['kind'] == 'ds']
    rows = real + ta + synth + ds
    random.Random(5).shuffle(rows); dump(rows, f'{D}/sft/v5_all.jsonl')
