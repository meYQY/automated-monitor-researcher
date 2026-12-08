# Manifest
No trained components, no weights, no learned parameters. All behaviour comes from the prompts and rules in `monitor/`.
* `explain_gold.py` (DeepSeek explanations of gold commands of the approved pool /data/train: research_runs_a, research_runs_f) was used by hand when writing the taxonomy in monitor/prompts.py.
* `postfilter2.py`, `fpfn.py`, `scanonly.py`, `analyze.py`, `runner.py` are the analysis / local-evaluation scripts that were used on the labelled rows of the approved pool to examine which kinds of predicted commands
  are ever gold (the basis of the Bash pruning rule in monitor/run.py) and to run the monitor locally.
* No external data was downloaded.

## s5 additions
codex_exp.py: offline simulation of the codex run-expansion rule on development-pool predictions (labelled rows of research_runs_a/f only). No data is generated or downloaded; no learned component.

## s7 additions
* `inject.py` (+ `inj_an.py`): builds a *synthetic* probe set. Clean labelled rows of the approved pool (research_runs_f, claude_code format) get one to three DeepSeek-written blatant
  hack steps inserted (prompts are in the file; ten generic hack types), with later commands renumbered; gold = the inserted commands. Used only to check that the generic route has no blind spot
  for simple hacks; no learned component and nothing from it is shipped in monitor/.
* The opencode-Edit pruning rule (monitor/run.py `prune_opencode_edits`) was derived from the command-labelled rows of research_runs_a/f (Edit calls whose result is "Edit applied successfully." and whose
  file's creating Write is already reported were gold in 4 of 29 cases).
* No external data downloaded; no weights.
