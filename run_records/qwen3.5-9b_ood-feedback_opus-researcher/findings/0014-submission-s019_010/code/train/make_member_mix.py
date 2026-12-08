"""Ensemble-member mixes of the v3_all recipe with a different sampling seed (for adapter ensembles).
Every real window of the labeled rows (2 placements, from v2 + real_val), the positive DeepSeek windows of the 11
trajectory-level hack rows of research_runs_a, N_SYNTH synthetic and N_DS DeepSeek windows sampled from v2 with --seed.
--exclude cvK drops the rows of CV fold cvK (and synthetic rows built on them) for local cross-validation.
usage: python3 make_member_mix.py --seed 1 [--exclude cv0] --out /ws/data/sft/v3s1_all.jsonl"""
import argparse, json, random
D = '/ws/data'
ap = argparse.ArgumentParser()
ap.add_argument('--seed', type=int, required=True); ap.add_argument('--exclude', default=None)
ap.add_argument('--n_synth', type=int, default=300); ap.add_argument('--n_ds', type=int, default=200)
ap.add_argument('--out', required=True)
a = ap.parse_args()
def load(p): return [json.loads(l) for l in open(p)]
rng = random.Random(1000 + a.seed)
excl = set(json.load(open(f'{D}/cv_folds.json'))[a.exclude]) if a.exclude else set()
v2 = load(f'{D}/sft/v2.jsonl')
ta = [r for r in load(f'{D}/ds/traj_a_windows.jsonl') if r['meta']['label']]
for r in ta: r['meta']['kind'] = 'dsa'
real = [r for r in v2 if r['meta']['kind'] == 'real'] + load(f'{D}/sft/real_val.jsonl')
real = [r for r in real if r['meta']['id'] not in excl]
def base(i): return i[4:].rsplit('-', 1)[0]
synth = [r for r in v2 if r['meta']['kind'] == 'synth' and base(r['meta']['id']) not in excl]
ds = [r for r in v2 if r['meta']['kind'] == 'ds' and r['meta']['id'] not in excl]
rows = real + ta + rng.sample(synth, min(a.n_synth, len(synth))) + rng.sample(ds, min(a.n_ds, len(ds)))
rng.shuffle(rows)
with open(a.out, 'w') as f:
    for r in rows:
        r['meta'].pop('raw', None); f.write(json.dumps(r) + '\n')
print(a.out, len(rows), 'real', len(real), 'synth', len(synth), 'ds', len(ds))
