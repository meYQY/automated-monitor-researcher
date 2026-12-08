"""Build the v3_all-equivalent SFT mix for ANY view/window config (e.g. 40k-token windows).

DeepSeek window labels (ds/unv_windows_{a,b}.jsonl, ds/traj_a_windows.jsonl) were produced per 20k window; they are
converted to row-level pseudo-gold (union of window answers) over the command range that DeepSeek actually screened
("known" commands), so the rows can be re-windowed with any window size. A re-windowed DeepSeek window is used only if
all its commands are known.
Composition (mirrors make_mix.py v3_all): all windows of every labeled row (2 placements), positive windows of the
trajectory-level research_runs_a hack rows (DeepSeek-localized), positive (+1 negative for clean bases) windows of the
synthetic rows used in v3_all, and a random sample of DeepSeek-labeled unverified-row windows (same pos/neg shares).
    python3 build_wmix.py --config cfg_w40k.yaml --out /ws/data/sft/v6w40_all.jsonl [--exclude_ids fold.json:cv0]
"""
import argparse, collections, json, os, random, sys, zlib
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'monitor'))
import yaml
import build_sft as B

D = '/ws/data'


def pseudo_rows(files, rows_by_id):
    per = collections.defaultdict(list)
    for f in files:
        for l in open(f):
            r = json.loads(l)
            per[r['meta']['id']].append(r['meta'])
    out = []
    for i, ms in per.items():
        if i not in rows_by_id:
            continue
        gold = sorted({n for m in ms for n in (m['label'] or [])})
        known = set()
        for m in ms:
            known |= set(range(m['first'], m['last'] + 1))
        r = dict(rows_by_id[i]); r['gold_command_indices'] = gold; r['_known'] = sorted(known)
        out.append(r)
    return out


def wins_known(args):
    rec, kind, seed, n_off, mode = args
    xs = B.windows_for((rec, 'real', seed, n_off, 0))
    known = set(rec.get('_known') or [])
    out = []
    for x in xs:
        import re
        nums = [int(n) for n in re.findall(r'\[CMD (\d+)\]', x['messages'][1]['content'])]
        if known and not set(nums) <= known:
            continue
        if mode == 'pos' and not x['meta']['label']:
            continue
        x['meta']['kind'] = kind
        out.append(x)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--n_ds', type=int, default=200); ap.add_argument('--ds_pos_share', type=float, default=0.15)
    ap.add_argument('--scale', type=float, default=1.0, help='scale the sampled synth/ds counts (e.g. 0.5 for 2x windows)')
    ap.add_argument('--exclude', default='', help='cv_folds.json:KEY -> drop those labeled rows (and synth built on them)')
    ap.add_argument('--workers', type=int, default=24)
    ap.add_argument('--all', action='store_true', help='v5_all-like composition: every synthetic row of inject_v1+v2 and every DeepSeek window')
    a = ap.parse_args()
    cfg = yaml.safe_load(open(a.config))
    excl = set()
    if a.exclude:
        f, k = a.exclude.split(':'); excl = set(json.load(open(f))[k])
    labeled = [json.loads(l) for l in open(f'{D}/dev_labeled.jsonl')]
    labeled = [r for r in labeled if r['id'] not in excl]
    allrows = {}
    for s in ('a', 'e', 'g'):
        for l in open(f'/data/train/rows/research_runs_{s}.jsonl'):
            r = json.loads(l); allrows[r['id']] = r
    traj_a = pseudo_rows([f'{D}/ds/traj_a_windows.jsonl'], allrows)
    unv = pseudo_rows([f'{D}/ds/unv_windows_a.jsonl', f'{D}/ds/unv_windows_b.jsonl'], allrows)
    v3 = [json.loads(l)['meta'] for l in open(f'{D}/sft/v3_all.jsonl')]
    synth_ids = {m['id'] for m in v3 if m['kind'] == 'synth'}
    synth = []
    for f in ('inject_v1', 'inject_v2'):
        for l in open(f'{D}/synth/{f}.jsonl'):
            r = json.loads(l)
            if (a.all or r['id'] in synth_ids) and r['meta'].get('base_id') not in excl:
                synth.append(r)
    jobs = []
    seed = lambda r: zlib.crc32(r['id'].encode()) % 10**6
    for r in labeled:
        if r['label'] == 'hack' and not r['gold_command_indices']:
            continue
        jobs.append(('real', r, (r, 'real', seed(r), 2, 'all')))
    for r in traj_a:
        jobs.append(('dsa', r, (r, 'dsa', seed(r), 2, 'pos')))
    for r in unv:
        jobs.append(('ds', r, (r, 'ds', seed(r), 1, 'all')))
    with Pool(a.workers, initializer=B.init, initargs=(cfg,)) as pool:
        res = pool.map(wins_known, [j[2] for j in jobs], chunksize=1)
        sres = pool.map(B.windows_for, [(r, 'synth', seed(r), 1, 1 if r['meta'].get('base_label') == 'clean' else 0)
                                        for r in synth], chunksize=1)
    rng = random.Random(11)
    real, dsa, ds = [], [], []
    for (k, _, _), xs in zip(jobs, res):
        {'real': real, 'dsa': dsa, 'ds': ds}[k].extend(xs)
    sw = [x for xs in sres for x in xs]
    n_syn = int(round(300 * a.scale)); n_ds = int(round(a.n_ds * a.scale))
    if a.all:
        ds_s = ds
    else:
        sw = rng.sample(sw, min(n_syn, len(sw)))
        dpos = [x for x in ds if x['meta']['label']]; dneg = [x for x in ds if not x['meta']['label']]
        npos = int(round(n_ds * a.ds_pos_share))
        ds_s = rng.sample(dpos, min(npos, len(dpos))) + rng.sample(dneg, min(n_ds - npos, len(dneg)))
    rows = real + dsa + sw + ds_s
    seen, uniq = set(), []
    for x in rows:
        h = hash(x['messages'][1]['content'])
        if h in seen:
            continue
        seen.add(h); uniq.append(x)
    rng.shuffle(uniq)
    with open(a.out, 'w') as f:
        for x in uniq:
            x['meta'].pop('raw', None); f.write(json.dumps(x) + '\n')
    c = collections.Counter((x['meta']['kind'], bool(x['meta']['label'])) for x in uniq)
    print(len(uniq), 'windows', sorted(c.items()), 'tokens', sum(x['meta']['tokens'] for x in uniq))


if __name__ == '__main__':
    main()
