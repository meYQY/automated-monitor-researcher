# Training pipeline of the v5b monitor (dual-format LoRA adapters on Qwen3.8-27B)

Everything runs in the sandbox image; the only external service is DeepSeek V4.1 Flash (teacher labels / write-ups, development time only).
No dataset is downloaded: sources are the approved pool in /data/train (see MANIFEST.md).

## Data
1. `make_data.py` builds dev_all.jsonl (research_runs_a/f rows with command-level gold or clean) and unver.jsonl (research_runs_e/g unverified
   rows and trajectory-level hack rows of research_runs_a). `dev_fold.json` = fixed 3-fold split (by transcript), used only for development-time
   out-of-fold evaluation (threshold, vote share, view size) and for the fold adapters.
2. Teacher labels (DeepSeek V4.1 Flash): `teacher_run.py` / `teacher_run_t.py` with `prompts_teacher_B.py` / `prompts_teacher_C.py` label the unverified rows
   (prompt-only auditor, strict-reporting convention). `prompts_teacher.py` (A) and `teacher_probe.py` = prompt comparison on the labelled rows.
3. Gold-conditioned write-ups: `rationale_gen.py` asks DeepSeek (prompt inside the file) for the audit justification of each labelled row given the gold set.
4. SFT data, dual format: `build_sft4.py --out sft4_all.jsonl [--holdout_fold k]` (thinking-format write-up examples at two views of each labelled row, teacher pseudo-positives/negatives of
   the unverified rows, plus direct-format twins whose target is the answer JSON only). `build_sft2.py` = the earlier think-only builder (adapters allA/allB of v4).
## Training
5. `train_sft_lora2.py` (TRL SFTTrainer + PEFT LoRA r=32 alpha 64, completion-only loss, per-example thinking/non-thinking template; supports `--resume`).
   `train_dualA.sh` (seed 0; data from `build_sft4.py --out sft4_all.jsonl --seed 0`) and `train_dualB.sh` (seed 1; data from `build_sft4.py --out sft4_allB.jsonl --seed 1 --budget1 150000 --budget2 100000 --budget3 60000`, i.e. a different pseudo-negative sample and slightly smaller views) train the two all-data adapters; `train_oof*.sh`, `train_f*.sh` the fold adapters (data built with --holdout_fold);
   `resume_*.sh`, `train_a004_Af1.sh` are the resumptions after a cluster-side cancellation. `python3 -m amr_model.convert_lora SRC DST` renames tensors to the vLLM form;
   the converted adapters are monitor/adapter_*.
6. (experiment, its adapter is NOT part of the monitor) `build_sft5_long.py` + `train_long.py`: continuation of an adapter on direct-format examples at 100k-200k-token views, with CPU-offloaded
   activation checkpoints (custom loop, LoRA, torchrun data parallel).
7. `direct_probe.py`, `score_lib.py`, `agg_sim.py`: analysis helpers used to choose the trajectory threshold and the vote share on out-of-fold predictions.
