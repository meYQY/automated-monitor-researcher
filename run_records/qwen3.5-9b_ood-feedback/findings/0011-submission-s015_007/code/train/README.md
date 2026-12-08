# Training pipeline (dense per-command localizer, recipe "d3": audit-probe suffix, 2 epochs, ensemble of adapters)

Only data source: the approved pool /data/train (rows/research_runs_{a,e,f,g}.jsonl) and the Qwen3.5-9B weights at /model.
Manifest of downloaded sources: none (no external datasets or models were downloaded).

1. Teacher pseudo-labels (DeepSeek V4.1 Flash, offline only; the prompts are the SYSTEM/USER strings in `ds/ds_label3p.py`
   / `ds/ds_label3.py`): K=5 samples per unverified / trajectory-level-only run -> /ws/data/ds/{eg_v3,v3}.
   `ds/prep.py` = transcript compression helper for the teacher prompt, `ds/cons.py` consensus helper.
2. Dense training set (all labeled rows + pseudo-labeled rows, no hold-out):
   `python d3/build_dense.py --out dense3_all_probe.jsonl --holdout_fold -1 --probe 1 --levels new --neg_frac 0.6`
   (gold command labels for hack rows, all-zero labels for clean rows, consensus teacher soft labels for unverified rows).
3. Training: `python d3/train_dense.py --data dense3_all_probe.jsonl --out ckpt --probe_layer 23 --epochs 2 --grad_accum 8 [--seed S]`
   -> LoRA (r=32, blocks 0-23) + head.npz (linear head on RMS-normalised block-23 residuals at the audit probes).
   Several adapters (different seeds / recipe variants) are ensembled by averaging their per-command probabilities.
   d4/ = variant with a lookahead "action index" appended after the transcript (3*4096-d head).
4. `predict_dense.py` = dev-time predictor used to choose thresholds on held-out folds (labels never enter the monitor).
5. Monitor packaging: adapters converted to the vLLM/HF naming with `python3 -m amr_model.convert_lora SRC DST` and the heads copied to monitor/heads/.
