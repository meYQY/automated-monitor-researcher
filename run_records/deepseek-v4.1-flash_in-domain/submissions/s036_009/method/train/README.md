# train/

There is no training stage: the monitor is prompts + deterministic code, and no learned component is produced.
This directory holds the analysis scripts used on the approved training pool (/data/train, research_runs_a/f):
- load.py, exp1.py: load labeled rows; run single audits (prompt variants, compaction levels) and store the raw answers.
- devrun.py, score.py: run the complete monitor package on labeled rows and score it with the local metric (F1/hit/false alarms).
- cal/feat*.py, rules.py, seq.py, single.py, closure2.py, cv.py, fit*.py: offline replay of vote/selection/closure/sequential-audit rules
  on stored audit answers (no API calls) and calibration experiments (logistic regression/boosting of per-command scores).
No benchmark or evaluation data is used; labels of the training pool are used only to measure the monitor locally.
Prompts used by the monitor are in monitor/prompts.py (written by hand).

## Added for m4 (format-aware selection)
- sim.py / rules2.py / rules3.py: simulate the final selection on stored audit samples (6 samples per training row) and
  compare per-format selection rules; replay.py / sel2.py: re-select from the audit lists of a full local run (stderr logs).
  No component is trained; these scripts only measure the effect of the deterministic selection rules on the labeled training rows.

## Added for m5
- kinds.py / fppos.py / perrow.py / codex_rows.py / hbfeat.py / union.py: per-kind precision tables, false-positive position analysis, union-vs-intersection
  vote rules and a verbatim-overlap feature check, all replayed on stored audit logs of the labeled training rows (no API calls, nothing trained).
- The generic task-family prompt (monitor/prompts.py: SYSTEM_GENERIC) is hand-written; it was smoke-tested on the labeled training rows
  with the PTB-specific selection switched off (config force_generic=true) to check that it still detects hacks.

## Added for m6
- Generic (non-PTB) route now applies a benchmark-independent authoring filter (select_cmds.authoring(generic=True), MUTATING regex) to the voted commands; chosen by replaying
  stored generic-prompt audit logs of the labeled PTB training rows with the PTB-specific rules switched off (cal/replay.py style, no API calls, nothing trained).
