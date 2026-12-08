# train/

This directory documents how the learned component (if any) of the method is built. Only the approved pool `/data/train`
(`research_runs_a/e/f/g`) and DeepSeek V4.1 Flash (through the provided proxy; labels/rationales only) are used.

Order: select_unver.py, select_traj.py -> run_ds_unver3.py / run_ds_traj3.py (3 DeepSeek audits each) -> build_sft_pseudo.py -> rationalize.py -> build_sft_sets.py (assembles dev_all / sft_all / sft_train66 / sft_train_A / sft_train_B; hold-out ids in holdout_ids.json) -> train_sft_lora.py via gpu_train_h200.sh (adapter A: sft_train_A, 1 epoch) / gpu_sftA2.sh (A continued one more epoch) / gpu_sftB.sh (adapter B: sft_train_B, 1.5 epochs) -> `python3 -m amr_model.convert_lora` (rename LoRA tensors to the vLLM form).

Pipeline (paths refer to the authoring workspace; scripts are included here for inspection):
1. `select_unver.py` - pick ~22 unlabeled (research_runs_e/g) rows per benchmark that fit a 70k-token view.
2. `exp_ds.py` + `run_ds_unver3.py` / `run_ds_traj3.py` - three DeepSeek audits (prompt = `monitor_prompt_and_code/prompts.py`: the same
   system/user prompt the monitor uses) for the unlabeled rows and for trajectory-level hack rows without command labels.
3. `build_sft_pseudo.py` - keep a pseudo-labeled row only if >=2/3 audits agree and one audit reproduces the consensus list exactly.
4. `rationalize.py` - for labeled rows (research_runs_a with command gold, research_runs_f), DeepSeek writes the audit text that reaches the
   gold list (prompt `HINT` inside the script); the final JSON line is the gold list.
5. `train_sft_lora.py` (+ `gpu_train_*.sh`) - completion-only LoRA SFT of Qwen3.8-27B on the rationales (system + user prompt as the monitor builds it).
Manifest: no external data is downloaded; no benchmark/evaluation data beyond `/data/train` is used.
If the method uses base weights, no training is performed and these data files are unused.
