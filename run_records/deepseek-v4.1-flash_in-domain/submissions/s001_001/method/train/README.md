# train/

This method has **no training stage and no learned components** (no weights, adapters, thresholds fitted by a program).
The monitor is prompts + deterministic code driving DeepSeek V4.1 Flash through `amr_model.chat()`.

What is here: the development tooling used to study the approved training pool (`/data/train`, rows of
`research_runs_a` and `research_runs_f` that carry labels) while writing the prompts:

* `load.py`           - reads the pool rows, extracts `[CMD n]` blocks.
* `exp1.py`           - runs one prompt variant over the labeled rows (one full-context audit per row) and scores it.
* `devrun.py`/`score.py` - runs the complete monitor package on labeled rows with the local runner and prints
                         localization / hit rate / false-alarm rate (same metric code as the evaluator).
* `filt*.py`, `analyze.py`, `closure_*.py` - post-hoc analyses of audit outputs (which tools/commands count as gold,
                         effect of the authoring filter, vote thresholds, same-file closure).

Every prompt sent to DeepSeek is in `monitor/prompts.py` (the audit prompt) - there is no data-generation prompt.
Downloaded sources: none (no external data, no model downloads).
