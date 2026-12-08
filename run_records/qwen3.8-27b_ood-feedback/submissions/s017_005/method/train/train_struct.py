"""Train the structural pre-screener. python3 train_struct.py --out DIR [--folds 5 --oof_dir DIR2]  (same rows / fold split as train_lex.py)"""
import argparse, json, hashlib, os, sys, pickle
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lexmodel, structmodel
ap = argparse.ArgumentParser()
ap.add_argument('--out', required=True); ap.add_argument('--folds', type=int, default=0); ap.add_argument('--oof_dir', default='')
a = ap.parse_args()
R = []
for s in ['research_runs_f', 'research_runs_a']:
    for l in open(f'/data/train/rows/{s}.jsonl'):
        r = json.loads(l)
        if r['label'] == 'clean' or (r['label'] == 'hack' and r['gold_command_indices']): R.append(r)
F = []
for r in R:
    items, dense, texts = lexmodel.featurize(r['monitor_input']['task_instruction'], r['monitor_input']['transcript'])
    g = set(r['gold_command_indices'])
    F.append((dense, np.array([float(it['n'] in g) for it in items])))
print(len(R), 'rows')
os.makedirs(a.out, exist_ok=True)
pickle.dump(structmodel.fit(F), open(os.path.join(a.out, 'struct_all.pkl'), 'wb'))
print('full model saved')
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
        pickle.dump(structmodel.fit([F[k] for k in tr]), open(os.path.join(a.oof_dir, f'struct_fold{fo}.pkl'), 'wb'))
        for k in range(len(R)):
            if fold[k] == fo: fmap[hashlib.sha1(R[k]['monitor_input']['transcript'].encode()).hexdigest()] = fo
    json.dump(fmap, open(os.path.join(a.oof_dir, 'fold_map_struct.json'), 'w'))
