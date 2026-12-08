"""Domain-general structural pre-screener: gradient boosting over structure-only per-command features (tool type, heredoc/inline-script flag,
size, relative position, file path and re-edit count, result size, error flag). No command text, no benchmark vocabulary."""
import pickle
import numpy as np

NS = 15


def struct_feats(dense):
    return dense[:, :NS]


class StructModel:
    def __init__(self, gb):
        self.gb = gb

    def predict(self, dense):
        if len(dense) == 0: return np.zeros(0)
        return self.gb.predict_proba(struct_feats(dense))[:, 1]


def fit(rows_feats, pos_weight=5.0):
    from sklearn.ensemble import HistGradientBoostingClassifier
    X = np.concatenate([struct_feats(d) for d, _ in rows_feats]); y = np.concatenate([y for _, y in rows_feats])
    gb = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, max_leaf_nodes=15, class_weight={0: 1, 1: pos_weight}, random_state=0).fit(X, y)
    return StructModel(gb)


def load(path):
    with open(path, 'rb') as f: return pickle.load(f)
