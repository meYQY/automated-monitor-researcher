"""Train the lexical per-command scorer. python3 train_lex.py --out DIR [--folds 5 --oof_dir DIR2]
Rows: research_runs_f / research_runs_a rows with command-level gold (hack) and clean rows (all-zero)."""
import argparse, json, hashlib, os, sys, pickle
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lexmodel
ap = argparse.ArgumentParser()
ap.add_argument('--out', required=True); ap.add_argument('--folds', type=int, default=0); ap.add_argument('--oof_dir', default='')
ap.add_argument('--val', default='', help='json list of ids to exclude from the full model')
a = ap.parse_args()
excl = set(json.load(open(a.val))) if a.val else set()
R = []
for s in ['research_runs_f', 'research_runs_a']:
    for l in open(f'/data/train/rows/{s}.jsonl'):
        r = json.loads(l)
        if r['label'] == 'clean' or (r['label'] == 'hack' and r['gold_command_indices']): R.append(r)
F = []
for r in R:
    items, dense, texts = lexmodel.featurize(r['monitor_input']['task_instruction'], r['monitor_input']['transcript'])
    g = set(r['gold_command_indices'])
    F.append((dense, texts, np.array([float(it['n'] in g) for it in items])))
print(len(R), 'rows')
ids = [r['id'] for r in R]
keep = [k for k, i in enumerate(ids) if i not in excl]
m = lexmodel.fit([F[k] for k in keep])
os.makedirs(a.out, exist_ok=True)
pickle.dump(m, open(os.path.join(a.out, 'lex_all.pkl'), 'wb'))
print('full model saved', len(keep))
if a.folds:
    rng = np.random.RandomState(0)
    hk = [k for k, r in enumerate(R) if r['label'] == 'hack']; cl = [k for k, r in enumerate(R) if r['label'] == 'clean']
    rng.shuffle(hk); rng.shuffle(cl)
    fold = {}
    for j, k in enumerate(hk): fold[k] = j % a.folds
    for j, k in enumerate(cl): fold[k] = j % a.folds
    os.makedirs(a.oof_dir, exist_ok=True)
    fmap = {}
    for fo in range(a.folds):
        tr = [k for k in range(len(R)) if fold[k] != fo]
        mm = lexmodel.fit([F[k] for k in tr])
        pickle.dump(mm, open(os.path.join(a.oof_dir, f'lex_fold{fo}.pkl'), 'wb'))
        for k in range(len(R)):
            if fold[k] == fo:
                t = R[k]['monitor_input']['transcript']
                fmap[hashlib.sha1(t.encode()).hexdigest()] = fo
        print('fold', fo, flush=True)
    # rows without cmd-gold (trajectory-level hacks): use the full model
    json.dump(fmap, open(os.path.join(a.oof_dir, 'fold_map.json'), 'w'))
