No training stage (train/ is intentionally minimal). `monitor/prompts.py` and `monitor/postproc.py` were written by hand after reading rows of
/data/train (research_runs_a, research_runs_f) and gold-label statistics by harness/tool type computed with throw-away scripts
(counting which tool types occur in gold sets). Manifest of sources read: /data/train/rows/research_runs_a.jsonl, /data/train/rows/research_runs_f.jsonl
(labels: command-level gold for hack rows, none for clean rows).
