# train/

No training stage: the monitor uses the base Qwen3.8-27B weights; nothing is trained and no training data is built.

`ds_views.py` documents the only use of an external model during development: DeepSeek V4.1 Flash (through the provided proxy) was
called with the monitor's own prompts (`../monitor/prompts.py`, rendered with `core.make_prompt`) on labeled rows of the approved pool
`/data/train` (research_runs_a/f) and on some unlabeled rows (research_runs_e/g) to check the wording of the audit prompts. No DeepSeek
output is part of the monitor. All prompts sent to DeepSeek are the ones in `monitor/prompts.py` (system prompt + user head + one of the closing
instructions `generic`, `data`, `models`, `time`, `dirs`, `eval`). Sources: only `/data/train` (no downloads).
