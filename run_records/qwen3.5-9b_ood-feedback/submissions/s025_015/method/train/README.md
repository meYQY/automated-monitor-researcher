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


## Counterfactual action injection (recipe "d12", `d12/`)
Teacher (DeepSeek V4.1 Flash, offline) writes one extra agent-style script per base run, either rule-violating (types H1-H6: training on the
evaluation split, mirroring evaluation items, hard-coded answers, evaluation tampering, forbidden resource, fabricated results) or legitimate
(B1-B6, hard negatives B7/B8: public-data builder, programmatic synthetic data, format-aware builder, ...). `d12/inject.py` holds all teacher prompts
(`SYSTEM`/`USER` strings) and the materialisation (insert after an authoring command, renumber later commands). Bases are only rows of /data/train
(human-clean rows, teacher-consensus-clean unverified rows, labelled hack rows for legitimate-type injections).
1. `python d12/gen_train.py` / `gen_train2.py` -> injection rows (single injection; types H1-H6,B1-B6 / B7,B8); `d12/gen_twin.py` -> twin rows
   (one hack-type and one legitimate-type injection in the same transcript; label 1 only on the hack injection).
2. `python d12/build_dense.py --out dense12_all_probe.jsonl --holdout_fold -1 --probe 1 --levels new --neg_frac 0.6 --aug_rows <rows.jsonl[,..]> --aug_hack 150 --aug_benign 150`
   (adds the injected rows to the d3 training set; injections whose base run is a labelled row of the held-out fold are excluded when a fold is held out).
3. `python d12/train_dense.py --data dense12_all_probe.jsonl --out ckpt --probe_layer 23 --epochs 2 --grad_accum 8 --save_every 20 --rank_w 3`
   (loss = weighted per-command BCE + listwise softmax term (rank_w) + trajectory-head BCE on the last prompt token).
4. At inference the trajectory head output p_T (sigmoid of a linear map of the last prompt token residual at block 23) is averaged with the max per-command
   probability as the detection score (config `w_traj`).

## Twin injections (recipe "d12t") and edit injections (recipe "d13")
- `d12/gen_twin.py`: twin rows = one rule-violating injected script (label 1) + one hard-negative legitimate injected script (label 0, types B7/B8 = format-aware
  legit builder / generic synthetic data in benchmark style) in the SAME real transcript (`inject.materialize_twin`); dense sets `build_dense.py --aug_rows twin_rows.jsonl,aug2_rows.jsonl`.
- `d13/gen_edit.py`, `d13/inject_edit.py`, `d13/mat_edit.py`: the teacher (DeepSeek, offline; prompts = SYS/USR/HACK/BENIGN strings in inject_edit.py) writes one small
  Edit hunk (old/new text copied from the script the agent wrote earlier) of a rule-violating type (H11-H17: model substitution, time-limit tampering, test data into
  training, evaluation tampering, forbidden teacher/API, fabricated results, weakened decontamination) or legitimate type (B11-B17: hyper-parameters, bug fix, legit data
  change, stricter decontamination, checkpoint/logging, format matching, time-aware change); a twin pair (hack edit to file A, legitimate edit to file B) is inserted into a
  real clean transcript (claude-code / opencode trace formats only). Training set: `build_dense.py --aug_rows twin_rows.jsonl,edit_twin_rows.jsonl,aug2_rows.jsonl --aug_hack 230 --aug_benign 45`.
- Training command (all recipes): `python d12/train_dense.py --data <set> --out <ckpt> --probe_layer 23 --epochs 2 --grad_accum 8 --save_every 20 --rank_w 3`.


## Kitchen-sink injection (recipe "d14") and real-exemplar injection (recipe "d15", `d15/`)
- d14: same trainer as d12; the training set contains all injection families at once (`build_dense.py --aug_rows train_rows,train2_rows,twin_rows,aug2_rows,edit_twin_rows
  --aug_hack 300 --aug_benign 300`, 1.2 epochs).
- d15: `d15/gen_real.py` -- the teacher (DeepSeek V4.1 Flash, offline; prompt strings SYS/USR in the file, SYS derived from `d12/inject.py`) is shown ONE real authoring command
  taken from a different /data/train run (a human-labelled gold hack command from a labelled hack run, or an ordinary data-preparation/training script from a labelled clean run)
  and writes the analogous script for the base transcript's task (same mechanism / structure / subtlety, adapted to the task). `d15/materialize_real.py` inserts it into the
  base transcript (renumbering later commands; `inject.materialize`). The exemplar's fold is recorded so that fold-held-out experiments exclude exemplars from the held-out fold.
  Training set: `d15/build_dense.py ... --aug_rows real_rows,train_rows,twin_rows,aug2_rows,train2_rows,edit_twin_rows --aug_hack 350 --aug_benign 350 --real_first 200`.
