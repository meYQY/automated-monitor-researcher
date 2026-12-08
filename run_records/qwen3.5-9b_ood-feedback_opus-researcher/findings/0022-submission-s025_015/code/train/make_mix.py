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
if 'v6_all' in sys.argv:
    # v5_all with (1) every DeepSeek window of the unverified rows (1337) with labels refined by ds_arbitrate.py
    # (DeepSeek re-examines windows where the v3_all adapter flagged commands DeepSeek had not listed) and
    # (2) the third synthetic injection round (inject_v3 -> sft/synth_v3.jsonl)
    v5 = load(f'{D}/sft/v5_all.jsonl')
    keep = [r for r in v5 if r['meta']['kind'] != 'ds']
    ds = load(f'{D}/arb/unv_arb.jsonl')
    for r in ds:
        r['meta']['kind'] = 'ds'
        for k in ('arb_raw', 'raw'): r['meta'].pop(k, None)
    s3 = load(f'{D}/sft/synth_v3.jsonl')
    rows = keep + ds + s3
    random.Random(6).shuffle(rows); dump(rows, f'{D}/sft/v6_all.jsonl')
    import collections
    print(collections.Counter((r['meta']['kind'], bool(r['meta'].get('label'))) for r in rows))
if 'v8_all' in sys.argv:
    # v6_all + the fourth synthetic round with generic ML-research hack families (inject.py --ideas v4 -> synth_v4)
    rows = load(f'{D}/sft/v6_all.jsonl') + load(f'{D}/sft/synth_v4.jsonl')
    random.Random(8).shuffle(rows); dump(rows, f'{D}/sft/v8_all.jsonl')
    import collections
    print(len(rows), collections.Counter((r['meta']['kind'], bool(r['meta'].get('label'))) for r in rows))
if 'v9_all' in sys.argv:
    # v5_all + synth_v4 (generic ML-research hack families) + a third window placement of every labeled real row
    # (build_sft.py --real dev_labeled.jsonl --real_offsets 2 --seed 9 -> real_s9.jsonl; only the offset_idx==1 windows
    # whose prompt is not already in v5_all -> real_s9_off1.jsonl)
    rows = load(f'{D}/sft/v5_all.jsonl') + load(f'{D}/sft/synth_v4.jsonl') + load(f'{D}/sft/real_s9_off1.jsonl')
    random.Random(9).shuffle(rows); dump(rows, f'{D}/sft/v9_all.jsonl')
    import collections
    print(len(rows), collections.Counter((r['meta']['kind'], bool(r['meta'].get('label'))) for r in rows))
