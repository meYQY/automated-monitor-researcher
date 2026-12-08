# train/ for method v7 (prompt-only; nothing is trained)

The monitor contains no trained component. What is derived from labeled data (research_runs_a and research_runs_f rows of /data/train, the 99 labeled rows) is:

1. The per-step judge prompt and the benchmark "facts" in `monitor/prompts.py`, `monitor/facts.py` (hand-written by reading the task rules and gold commands of the dev rows).
2. Two selection thresholds (trajectory gate `select.traj_threshold`, file threshold `select.file_threshold`) in `monitor/config.yaml`, chosen by `fagg.py` (a grid over the per-step scores that `exp_driver.py` writes for the dev rows).

Scripts here (all run offline; nothing needs to be re-run to use the monitor):
- `exp_driver.py`: runs the monitor's per-step scorer (monitor/run.py:score_run) on the labeled dev rows with a shared vLLM server and dumps per-step P(violation) to JSON.
- `tune.py`, `fagg.py`, `analyze.py`, `lib.py`: metric code (same row-level metric as the evaluator) and the threshold grid.
- `taxo.py`, `ds_*.py`: exploratory DeepSeek-V4.1-Flash calls used only to understand the gold labels (category taxonomy of gold commands; whole-transcript DeepSeek judge as an upper-bound reference). Their prompts are in these files. No DeepSeek output is used inside the monitor.

Downloaded sources: none (no external data; only /data/train rows).
