"""Fit the linear probe on frozen Qwen3.5-9B last-token activations of per-command views (dev rows only, gold labels).
python3 train_probe.py --acts /ws/data/acts/dev_all.npz --layer 24 --C 0.003 --q 0.3 --out probe.npz
Label of a view = 1 iff the command is a gold hack command of a hack row; all other candidates of hack rows and of clean rows are 0
(hack rows without gold are skipped). The threshold is the (1-q)-quantile of 2-fold (by row) out-of-fold scores."""
import argparse, json, sys
import numpy as np
sys.path.insert(0, '/ws/work')
from util import load
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
ap = argparse.ArgumentParser()
ap.add_argument('--acts', required=True); ap.add_argument('--layer', type=int, default=24); ap.add_argument('--C', type=float, default=0.003)
ap.add_argument('--q', type=float, default=0.3); ap.add_argument('--out', required=True); ap.add_argument('--folds', nargs=2, default=['/ws/data/foldA_ids.txt', '/ws/data/foldB_ids.txt'])
a = ap.parse_args()
rows = {r['id']: r for s in 'af' for r in load(s)}
d = np.load(a.acts); li = list(d['layers']).index(a.layer); X = d['H'][:, li].astype(np.float32); ids = d['ids']; ns = d['n']
y = np.array([1 if (rows[i]['label'] == 'hack' and int(n) in set(rows[i]['gold_command_indices'])) else 0 for i, n in zip(ids, ns)])
ok = np.array([(rows[i]['label'] == 'clean' or bool(rows[i]['gold_command_indices'])) for i in ids])
foldA = set(l.strip() for l in open(a.folds[0]) if l.strip()); inA = np.array([i in foldA for i in ids])
oof = np.zeros(len(y))
for tr, te in [(inA, ~inA), (~inA, inA)]:
    m = tr & ok; sc = StandardScaler().fit(X[m]); clf = LogisticRegression(C=a.C, max_iter=3000).fit(sc.transform(X[m]), y[m]); oof[te] = clf.decision_function(sc.transform(X[te]))
thr = float(np.quantile(oof[ok], 1 - a.q))
sc = StandardScaler().fit(X[ok]); clf = LogisticRegression(C=a.C, max_iter=3000).fit(sc.transform(X[ok]), y[ok])
coef = clf.coef_[0] / sc.scale_; intercept = float(clf.intercept_[0] - (sc.mean_ * coef).sum())   # score = x @ coef + intercept
np.savez(a.out, layer=a.layer, coef=coef.astype(np.float32), intercept=intercept, thr=thr)
print('views', len(y), 'pos', int(y[ok].sum()), 'thr', thr, 'train-score mean pos/neg', float((X[ok & (y == 1)] @ coef + intercept).mean()), float((X[ok & (y == 0)] @ coef + intercept).mean()))
