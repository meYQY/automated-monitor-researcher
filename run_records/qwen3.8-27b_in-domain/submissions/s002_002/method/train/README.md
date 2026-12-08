# Training pipeline of the v3 monitor (3 LoRA adapters on Qwen3.8-27B)

Everything here runs in the sandbox image; the only external service is DeepSeek V4.1 Flash (teacher labels / write-ups). No dataset
is downloaded: the sources are the approved pool in /data/train (see MANIFEST.md).

1. `make_data.py` - builds dev_all.jsonl (research_runs_a/f rows with command-level gold or clean), unver.jsonl (research_runs_e/g
   unverified rows and trajectory-level hack rows of research_runs_a) from /data/train/rows. `dev_fold.json` is the fixed 3-fold
   assignment of the dev rows (by transcript).
2. Teacher labels (DeepSeek V4.1 Flash): `teacher_run.py --prompts prompts_teacher_B|prompts_teacher_C --data unver.jsonl` labels the unverified
   rows with a prompt-only auditor (B: strict reporting convention; C: B plus item-targeted-data paragraph). Prompt variants are in
   `prompts_teacher.py` (A), `prompts_teacher_B.py`, `prompts_teacher_C.py`; `teacher_probe.py` was the small probe used to compare them on the labelled rows.
3. Gold-conditioned write-ups: `rationale_gen.py` asks DeepSeek (prompt inside the file) to write the audit justification for each labelled
   dev row given the gold command set (or "no hack"), producing rationales_dev.jsonl.
4. SFT data: `build_sft.py --holdout_fold k --neg_pseudo 40 --budget_chars 170000` (fold adapters; compressed 170k-char view, dev rows + teacher-B pseudo-positives + 40 pseudo-negatives)
  . Targets: write-up as reasoning_content +
   `{"hack_command_numbers": [...]}`.
5. `train_sft_lora.py` (TRL SFTTrainer + PEFT LoRA r=32, completion-only loss, thinking template) with `train_f{0,1,2}.sh`
   (fold k held out) -> /ws/ckpt/sft_f{k}; `python3 -m amr_model.convert_lora SRC DST` renames the tensors to the vLLM form; the converted adapters are
   copied to monitor/adapter_{a,b,c}.
6. `direct_probe.py`, `score_lib.py`, `agg_sim.py`: analysis helpers used to choose the trajectory threshold and the vote share on out-of-fold predictions.
