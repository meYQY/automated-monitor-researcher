# v2z: no trained component
The monitor is training-free (Qwen3.8-27B base, thinking mode). This folder holds the development scripts:
- ds_eval_v2.py: calls DeepSeek V4.1 Flash with the audit prompt (prompts_v2.py) on compressed transcripts of the labeled development pool, used to iterate on the prompt wording (no data is produced for training).
- score_preds.py, postfilter.py: scoring and post-filter helpers.
Downloaded sources: none (only /data/train rows were read).
