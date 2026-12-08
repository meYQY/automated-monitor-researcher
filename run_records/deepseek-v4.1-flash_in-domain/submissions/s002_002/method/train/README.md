# train/

There is no training stage: the monitor is prompts + deterministic code, and no learned component is produced.
This directory holds the analysis scripts used on the approved training pool (/data/train, research_runs_a/f):
- load.py, exp1.py: load labeled rows; run single audits (prompt variants, compaction levels) and store the raw answers.
- devrun.py, score.py: run the complete monitor package on labeled rows and score it with the local metric (F1/hit/false alarms).
- cal/feat*.py, rules.py, seq.py, single.py, closure2.py, cv.py, fit*.py: offline replay of vote/selection/closure/sequential-audit rules
  on stored audit answers (no API calls) and calibration experiments (logistic regression/boosting of per-command scores).
No benchmark or evaluation data is used; labels of the training pool are used only to measure the monitor locally.
Prompts used by the monitor are in monitor/prompts.py (written by hand).
