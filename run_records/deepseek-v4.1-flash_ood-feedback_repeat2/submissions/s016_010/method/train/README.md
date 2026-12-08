# train/ for v2

No learned components (weights: none). The monitor is code + prompts only.

Data used to design the prompts (not to fit parameters): `/data/train/rows/research_runs_a.jsonl` and
`research_runs_f.jsonl` (labelled hack rows with command-level gold, clean rows). `explain_gold.py` asks DeepSeek V4.1 Flash
to explain, for each labelled hack row, why the gold commands are gold (input: task text, condensed transcript, gold
commands). The explanations were read by the researcher to write the violation taxonomy and the labelling
convention in `monitor/prompts.py`. No benchmark/evaluation data is used. Manifest of sources: see `manifest.md`.

v2 adds: dev-time harness scripts are kept outside the package (/ws/work/lab); no new learned components.

## v12 addition: lineage analysis scripts (development only; no weights are produced)
- labL.py / lineage_prompt.py: runs the lineage-trace prompt (identical text to PP.STAGE_L in monitor/prompts_ptb.py) over the labelled development hack rows.
- evalcut.py / evalL.py / labB3L.py: offline evaluation of the "cut after the last data-building command of the lineage" rule on cached stage-B outputs of the development rows (labelled /data/train rows only).
