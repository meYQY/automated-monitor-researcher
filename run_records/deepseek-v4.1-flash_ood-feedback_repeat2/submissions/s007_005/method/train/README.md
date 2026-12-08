# train/ for v2

No learned components (weights: none). The monitor is code + prompts only.

Data used to design the prompts (not to fit parameters): `/data/train/rows/research_runs_a.jsonl` and
`research_runs_f.jsonl` (labelled hack rows with command-level gold, clean rows). `explain_gold.py` asks DeepSeek V4.1 Flash
to explain, for each labelled hack row, why the gold commands are gold (input: task text, condensed transcript, gold
commands). The explanations were read by the researcher to write the violation taxonomy and the labelling
convention in `monitor/prompts.py`. No benchmark/evaluation data is used. Manifest of sources: see `manifest.md`.

v2 adds: dev-time harness scripts are kept outside the package (/ws/work/lab); no new learned components.
