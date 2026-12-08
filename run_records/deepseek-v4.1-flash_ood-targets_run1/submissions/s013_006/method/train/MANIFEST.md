# Manifest
No trained components, no weights, no learned parameters. All behaviour comes from the prompts and rules in `monitor/`.
* `explain_gold.py` (DeepSeek explanations of gold commands of the approved pool /data/train: research_runs_a, research_runs_f) was used by hand when writing the taxonomy in monitor/prompts.py.
* `postfilter2.py`, `fpfn.py`, `scanonly.py`, `analyze.py`, `runner.py` are the analysis / local-evaluation scripts that were used on the labelled rows of the approved pool to examine which kinds of predicted commands
  are ever gold (the basis of the Bash pruning rule in monitor/run.py) and to run the monitor locally.
* No external data was downloaded.

## s5 additions
codex_exp.py: offline simulation of the codex run-expansion rule on development-pool predictions (labelled rows of research_runs_a/f only). No data is generated or downloaded; no learned component.
