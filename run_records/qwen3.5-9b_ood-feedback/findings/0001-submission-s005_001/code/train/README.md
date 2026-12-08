# Training pipeline (s1: dense per-command localizer, v1 recipe)

Only data source: the approved pool /data/train (rows/research_runs_{a,e,f,g}.jsonl) and the Qwen3.5-9B weights at /model.
Manifest of downloaded sources: none (no external datasets or models were downloaded).

1. Teacher pseudo-labels (DeepSeek V4.1 Flash, offline only; every prompt is the SYSTEM/USER string in `ds/ds_label3p.py`):
   `python ds/ds_label3p.py` (K=5 samples per unverified / trajectory-level-only run, written to /ws/data/ds/eg_v3 and /ws/data/ds/v3).
   `ds/prep.py` = transcript compression helper used for the teacher prompt, `ds/cons.py` consensus helper.
2. Dense training set: `python build_dense.py --out /ws/data/dense_all.jsonl` (gold command labels for hack rows, all-zero labels for
   clean rows, consensus teacher soft labels for unverified rows; see docstring of build_dense.py).
3. Training: `python train_dense.py --data /ws/data/dense_all.jsonl --out ckpt --probe_layer 23 --epochs 1 --grad_accum 8 --save_every 15`
   -> adapter (LoRA r=32 on blocks 0-23) + head.npz (linear head on RMS-normalised block-23 residuals); copied into monitor/adapter and monitor/head.npz.
4. `predict_dense.py` is the dev-time predictor used to pick thresholds on held-out folds (labels never enter the monitor).
