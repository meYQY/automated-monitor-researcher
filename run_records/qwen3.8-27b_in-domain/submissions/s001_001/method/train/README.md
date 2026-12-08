# v1 (prompt-only): nothing is trained
`monitor/prompts.py` is a copy of `prompts_teacher_C.py` (system + user prompt). `teacher_run.py` is the script that was used
during development to try prompt variants with DeepSeek V4.1 Flash on the labelled dev-train rows (research_runs_a/f);
no DeepSeek output is used by the monitor. No weights are produced.
