# train/ — probe-gated distilled per-command auditor (tvp)

Everything is built from the authorized training pool `/data/train/rows/*.jsonl` (research_runs_a and research_runs_f: rows with command-level gold labels and verified clean rows). Manifest of downloaded sources: none. DeepSeek V4.1 Flash is used offline for data generation only (prompt: `tview.py` SYS + `teacher_prompt.py`).
The unverified rows (research_runs_e, research_runs_g) are NOT used for any learned component of this method.

Learned components
1. **Student LoRA** (`monitor/adapter`, Qwen3.5-9B + LoRA r=16): distilled from teacher per-command audit notes.
   - `viewlib.py` (+ `lineage.py`): non-neural candidate extraction and per-candidate view (task rules, evidence commands, provenance/lineage commands, agent messages, command body, result, script/later references).
   - `run_tview_l.py IDS OUT`: DeepSeek judges every candidate view of the labeled rows (note + VERDICT) -> `data/tview_dev_lin.json` (copy of the output used).
   - `build_tv_sft.py --tdev data/tview_dev_lin.json --tunv none --out data/tv4_sft_dev.jsonl`: keeps notes consistent with the gold labels (clean rows: teacher No; hack rows: teacher Yes on gold commands, any note on non-gold commands; non-gold negatives subsampled) -> `data/tv4_sft_dev.jsonl` (1450 examples; copy of the file used).
   - `train_tv.py --data data/tv4_sft_dev.jsonl --out DIR --epochs 3 --max_tokens 9000` (all labeled rows; fold variants with `--holdout foldB_ids.txt` / `foldA_ids.txt` for out-of-fold evaluation via `tv_eval.py`). The saved adapter has vLLM-style key names; `tools/rename_lora.py` converts between the two namings (the submitted monitor uses the transformers engine and thus the base_model.model.model.layers.* naming).
2. **Linear probe** (`monitor/probe.npz`): `extract_views.py --ids IDS --out acts.npz` runs frozen base Qwen3.5-9B over every candidate view (same prompt as `monitor/tvlib.probe_text`) and stores the last-token residual stream of layers 12,16,20,24,28,31; `train_probe.py --acts acts.npz --layer 24 --C 0.003 --q 0.3 --out probe.npz` fits an L2-regularised logistic regression on gold labels (gold command = 1, every other candidate of hack rows and of clean rows = 0) and sets the threshold to the 70th percentile of two-fold (by row) out-of-fold scores.
3. **Gate parameters** (`monitor/config.json`: k, k_codex): chosen from out-of-fold analyses of fold students/probes (`tools/probe_and_analysis.py`, `tools/oof.py`, `tools/an_tvs.py`).

Tried and not used: pseudo-labelled unverified rows (SFT and probe), rationale/hard-example variants, reasoning-trace distillation, keep-all-negatives SFT, seed ensembles, learned trajectory-level re-gating on soft scores.
