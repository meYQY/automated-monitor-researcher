# train/ for method m5 (PTB-aware prompt monitor; no trained component)

The monitor has no weights, adapters, probes or fitted classifiers. What was *derived from labeled dev-train data* is:
1. the prompt text (rule taxonomy; definition of which commands are "hack commands"),
2. the operating point (n samples, vote fraction, min non-empty samples, write-command filter, clip levels).

Everything used to derive them is here:
- `exp/blocks.py`, `exp/common_ds.py`: transcript parsing and the compressed-view builder (same logic as monitor/ptb.py).
- `exp/explain_gold.py`: asks DeepSeek V4.1 Flash to explain, for each command-level labelled hack row of research_runs_a / research_runs_f, what the violation is and why the marked commands (and not neighbours) are the hack commands. Prompt is inline in the script. Output: `data_build/gold_explanations.jsonl` (used by hand to write the taxonomy and the hack-command definition in monitor/prompts.py; not used at inference).
- `exp/variants/v2..v5.py`: prompt variants evaluated with DeepSeek V4.1 Flash as a proxy reader of the dev rows (`exp/run_ds.py`, scoring with `exp/score_ds.py`, `score2.py`, `score3.py`; post-filters in `exp/post.py`, `exp/wl.py`). `variants/s2.py` is a rejected second-stage verifier prototype.
- Data sources: only /data/train/rows/research_runs_a.jsonl and research_runs_f.jsonl (labelled rows; e and g unverified rows unused). No downloaded sources (manifest: none).

Rebuild: `python3 exp/explain_gold.py` (needs the harness DeepSeek queue) then `python3 exp/run_ds.py --variant v5 --n 3` and `python3 exp/score3.py v5`.
Dev subsets: `/ws/data/dev.jsonl` = concatenation of the two source files; `dev88.jsonl` = labelled rows (hack with command gold + clean) in a seeded shuffle (see data_build/make_dev88.py).

## Additions in m5 (derived from the same dev data)
- Calibration cases in the system prompt (monitor/prompts.py, section "Calibration cases from audited runs") were written by hand from the patterns found by `exp/explain_gold.py` outputs (data_build/gold_explanations.jsonl); they describe generic patterns (benchmark dataset used as training data, failure-targeted data, hand-written mirrors of test items, eval-log loaders, prompt pools, scorer/tokenizer tampering, deadline edits, forbidden base model via string manipulation, out-of-directory model) and non-violations (reading data, generation_config edits, merging).
- `exp/variants/v6.py` is the DeepSeek proxy version of that prompt.
- Post-filter `bfcl_drop_edit`: in tasks whose instruction mentions the Berkeley Function Calling Leaderboard, Edit-type commands are dropped (in research_runs_a the labelled hack commands are the Write / apply_patch-add / shell commands that create each artifact version; 1 of 38 Edit commands is labelled vs 56 of 230 in research_runs_f). Derived by counting tool types of labelled commands (see exp/post.py and the analysis in the research report).
- vote_frac 0.25 (union of n=4 samples) and min_nonempty 2 chosen from the logged per-sample answers of the dev runs (exp/score_samples.py).
