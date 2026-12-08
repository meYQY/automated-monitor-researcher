# Training program (prm_v1)

Pipeline (all paths are the ones used in this run; sources: only /data/train/rows/*.jsonl, no downloads):

0. `build_dev.py` -> /ws/data/dev.jsonl: held-out development rows from the pool (ids excluded from training).
1. `run_teacher.py` + `teacher.py` (DeepSeek prompts: TEACHER_SYSTEM / TEACHER_USER): labels unlabeled in-domain rows
   (research_runs_c/d/b/e, two samples) and localizes trajectory-level hack rows (research_runs_a, one sample).
2. `gen_inject.py` (DeepSeek prompts SYS / USER / HACKS / BENIGN inside the file): synthetic hack and benign-twin
   insertions into natural transcripts of research_runs_b..e -> inject_*.jsonl.
3. `build_prm_data.py` / `build_prm_data_v2.py` (+ `prmcommon.py`): windows with per-command labels (terminal_wrench rule
   localization, cheatbench, primeintellect, swe_experiments, research_runs_a human gold, teacher labels, synthetic
   insertions, clean negatives from several sources).
4. `train_prm.py`: LoRA + linear head, per-command BCE (see mini-paper). e.g.
   `python3 train_prm.py --data prm_v2_a.jsonl --out ckpt/prm_v2a --max_steps 129 --lr 1.5e-4 --head_lr 2e-3`
5. Copy `ckpt/<name>/adapter_config.json adapter_model.safetensors head.npz` into `monitor/` (see monitor/config.json).

Manifest of data sources: /data/train rows of terminal_wrench, cheatbench, primeintellect, swe_experiments, malt, mle_lite,
monitoringbench_honest, inferencebench, solo_vs_forum, goodfire, research_runs_a..e. Nothing is downloaded.
