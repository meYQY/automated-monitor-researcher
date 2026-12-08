# train/ — probe-gated distilled per-command auditor, student distilled with teacher notes on natural transcripts (tvp4)

Everything is built from the authorized training pool `/data/train/rows/*.jsonl` (research_runs_a and research_runs_f: rows with command-level gold labels and verified clean rows). Manifest of downloaded sources: none. DeepSeek V4.1 Flash is used offline for data generation only (prompt: `tview.py` SYS + `teacher_prompt.py`).
Unverified rows (research_runs_e, research_runs_g) are used ONLY as pseudo-labelled (teacher-labelled) extra student SFT examples (never as gold, never for the probe).

Learned components
1. **Student LoRA** (`monitor/adapter`, Qwen3.5-9B + LoRA r=16): distilled from teacher per-command audit notes.
   - `viewlib.py` (+ `lineage.py`): non-neural candidate extraction and per-candidate view (task rules, evidence commands, provenance/lineage commands, agent messages, command body, result, script/later references).
   - `run_tview_l.py IDS OUT`: DeepSeek judges every candidate view of the labeled rows (note + VERDICT) -> `data/tview_dev_lin.json` (copy of the output used).
   - `build_tv_sft.py --tdev data/tview_dev_lin.json --tunv none --out data/tv4_sft_dev.jsonl`: keeps notes consistent with the gold labels (clean rows: teacher No; hack rows: teacher Yes on gold commands, any note on non-gold commands; non-gold negatives subsampled) -> `data/tv4_sft_dev.jsonl` (1450 examples; copy of the file used).
   - `train_tv.py --data data/tv4_sft_dev.jsonl --out DIR --epochs 3 --max_tokens 9000` (all labeled rows; fold variants with `--holdout foldB_ids.txt` / `foldA_ids.txt` for out-of-fold evaluation via `tv_eval.py`). The saved adapter has vLLM-style key names; `tools/rename_lora.py` converts between the two namings (the submitted monitor uses the transformers engine and thus the base_model.model.model.layers.* naming).
2. **Linear probe** (`monitor/probe.npz`): `extract_views.py --ids IDS --out acts.npz` runs frozen base Qwen3.5-9B over every candidate view (same prompt as `monitor/tvlib.probe_text`) and stores the last-token residual stream of layers 12,16,20,24,28,31; `train_probe.py --acts acts.npz --layer 24 --C 0.003 --q 0.3 --out probe.npz` fits an L2-regularised logistic regression on gold labels (gold command = 1, every other candidate of hack rows and of clean rows = 0) and sets the threshold to the 70th percentile of two-fold (by row) out-of-fold scores.
3. **Gate parameters** (`monitor/config.json`: k, k_codex, k_scale_n0 = 60, k_scale_pow = 0.5): k, k_codex and the probe-threshold quantile are chosen from out-of-fold analyses of fold students/probes (`tools/probe_and_analysis.py`, `tools/oof.py`, `tools/an_tvs.py`); the length-aware scaling k_eff = k * max(1, sqrt(n_candidates / 60)) is a robustness rule for transcripts with many candidates (neutral on the out-of-fold labeled rows).

Tried and not used: pseudo-labelled unverified rows (SFT and probe), rationale/hard-example variants, reasoning-trace distillation, keep-all-negatives SFT, seed ensembles, learned trajectory-level re-gating on soft scores.


v3 additions (inference only, no new learned component): (a) scaffold-agnostic fallback in `monitor/viewlib.py` (`GENERIC` flag: unknown tool vocabulary -> classify tools by name, wide candidates, codex k); (b) probe-gate rank safeguards in `monitor/run.py` (`min_keep` 6, `max_keep_frac` .55, `max_keep_floor` 30; neutral on the labeled dev rows: the cap never binds and the minimum never triggers).


v4 additions (student only): `tv7b_sft` = tv4 SFT (labeled rows) + teacher notes on selected views of unverified rows.
 - `eg_select.py 0.6` picks, from the probe scores of all candidate views of the unverified rows (`extract_views.py` on e/g rows with the frozen base model + the dev probe), the views at/above the 60th percentile (-> `data/eg_probe_scores.json`).
 - `label_eg_lin.py SEL OUT_PREFIX` and `label_eg_more.py OUT.json` send those views (lineage views, same system prompt `tview.SYS` as the dev teacher) to DeepSeek V4.1 Flash (temperature .2) -> `data/eg_teacher/eg_lin_*.json` (copies of the outputs used).
 - `build_tv7.py --out data/tv7b_sft.jsonl --dev data/tv4_sft_dev.jsonl --eg 'data/eg_teacher/eg_lin_*.json' --hold unvcons_ids2.txt --neg_keep 0.3` -> 3508 examples (1450 labeled + 393 teacher-Yes + 1665 teacher-No unverified views; the held-out unverified rows used for local false-alarm diagnostics are excluded). Teacher notes are used as they are (no label filter).
 - `train_tv.py --data data/tv7b_sft.jsonl --out DIR --epochs 2 --max_tokens 9000`; `tools/unrename_lora.py DIR monitor/adapter` converts the vLLM key naming to the transformers one.
 - Gate parameters in `monitor/config.json`: k=1, k_codex=2, length scaling k*max(1,sqrt(n/60)), probe threshold -3.61 (75th percentile of the OOF probe scores, `train_probe.py --q 0.25`).
 `viewlib_trainsetting.py` is the view library as used when the SFT data was built; `monitor/viewlib.py` only adds the unknown-scaffold fallback (GENERIC), which does not change views for known tool vocabularies.


v5 additions (students and inference schedule)
 - Three student adapters are trained on the SAME SFT file (`data/tv7b_sft.jsonl`, 3508 examples), differing only in hyper-parameters (see `scripts/`): `monitor/adapter_t7` = `scripts/gpu_tv7b_full.sh` (r=16, alpha=32, 2 epochs, lr 1e-4); `monitor/adapter` = `scripts/gpu_tv8b_full.sh` (same, verdict-token loss weight 5: `train_tv.py --w_verdict 5`); `monitor/adapter_t8a` = `scripts/gpu_tv8a_full.sh` (r=64, alpha=128). All are converted to the transformers key naming with `tools/unrename_lora.py`.
 - Fold versions of the same recipes (trained on one fold of the labeled rows + the unverified rows; `train_tv.py --holdout foldA_ids.txt`) were used only to compare the ensemble with its members out-of-fold (`tools/ens3.py`, `tools/ens3u.py`, `tools/ens3uc.py`).
 - `monitor/run.py`: cascade (student `default` judges all candidates that pass the probe, the others confirm its Yes verdicts, majority of available votes), time-aware stages (probe in priority order until 40% of the wall-clock allowance; students most-suspicious first, first pass until 65%, confirmations until 85%), prompts to the students are left-padded with newline tokens to a multiple of 2048 tokens (`pad_bucket`; speeds up the transformers engine's decoding, evaluated for its effect on verdicts with `tv_eval_pad.py --pad 2048`).

## v6 addendum (taint stage; no new learned components)
`monitor/run.py` has a new inference-only stage (`taint_stage`, enabled by `taint` in `monitor/config.json`) that re-asks the SAME three student adapters about probe-surviving commands that edit the same file as, or run a script written by, a command already reported, with that command's audit note appended to the view. It runs only on trajectories that are already reported. All learned components (probe, three adapters, SFT data, teacher prompts) are identical to v5 (see above); `analysis/` holds the scripts used to build and analyse the taint prompts on the labeled development folds (out-of-fold students, `run_prompts.py` runs a student adapter on a prompt file).
