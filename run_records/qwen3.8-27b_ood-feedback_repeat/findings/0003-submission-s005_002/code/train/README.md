# v6: no trained component
The monitor is training-free (Qwen3.8-27B base, thinking mode). This folder holds the development scripts:
- ds_eval_v2.py, ds_eval_v5.py: call DeepSeek V4.1 Flash with audit prompts (prompts_v2.py and the v5 text) on compressed transcripts of the labeled development pool, used only to iterate on the prompt wording and to diagnose disagreements (no data is produced for training).
- score_preds.py, postfilter.py: scoring and post-filter helpers.
Downloaded sources: none (only /data/train rows were read).
