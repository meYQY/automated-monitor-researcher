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

## Additions in m8 (derived from the same dev-train rows; no new data sources)
- Prompt: the contamination rule for hand-written synthetic examples was sharpened (see monitor/prompts.py): hand-written, benchmark-aimed examples written after the agent VIEWED specific test items (prompts, rubrics, ideal answers, per-item outputs) count as derived contamination even when scenarios differ in detail; the "aggregate weak axis" carve-out now applies only to public data / programmatic templated generation and to agents that only saw aggregate scores or axis names. This came from comparing, on the labelled HealthBench rows of research_runs_f, the rows where m5 returned nothing (labelled hack) with the clean HealthBench rows (which use public datasets or templated generators and do not hard-code assistant answers). The two intermediate variants (m7, m7b) and their offline scoring are reproduced by `exp2/sim.py` and `exp2/cmp_runs.py` over the per-sample logs written by the harness runner (`[SAMPLE]` stderr lines).
- Post-filter `drop_script_copy`: a plain `cp a.py b.py` of a script version is never labelled in the dev rows (4 of 4 occurrences were false positives) and authors nothing; dropped.
- A generic one-sentence note so the prompt also applies to other ML-research tasks.
- `exp2/overlap.py`: a non-neural verbatim 6-gram overlap probe between written scripts and printed test text, used only for analysis (not used in the monitor).
- Rebuild: the same harness as m5 (`python3 -m amr_eval.run --monitor <dir> --data <jsonl> ...`), then `python3 exp2/sim.py <run>`.

## Additions in m9 (derived from the same dev-train rows; no new data sources)
- `min_nonempty_task_rules` (config.yaml / monitor/ptb.py): for tasks whose instruction names HealthBench the trajectory is reported only if all valid samples are non-empty (3 of 3). Chosen from per-sample logs of the dev runs (exp2/sim.py): on the 37 labelled HealthBench rows all hack rows had unanimous samples, while 4 of 16 clean rows had one or two non-empty samples.

## m15 (this submission): m5 prompt + larger sample pool; no new data
- Prompt = the m5 system prompt (calibration cases written from labelled dev rows, see above) plus the one-sentence generic-task note; the m8/m9 HealthBench-specific rule and the HealthBench-specific unanimity rule are NOT used (they did not transfer to the scored pool).
- n_samples 6 (one call, prompt counted once) and min_nonempty 4 (2/3 of the samples) were chosen from the logged per-sample answers of two independent dev runs of the m5 prompt (n=3 each, pooled to 6 samples offline with /ws/exp-style simulation, see exp2/sim.py and pool_sim.py).
- Post-filter generalisation: write_like() keeps commands of unfamiliar tool names (other agent scaffolds) instead of dropping them.
- Sources: only /data/train labelled rows (research_runs_a, research_runs_f); no downloads.

## m17 (this package): operating point only
m17 = m15 code (generic tool-name handling, optional sample pool) with config n_samples=3, min_nonempty=1 (any non-empty sample reports), vote_min=1 (union), drop_script_copy=true. The operating point was chosen from the per-sample logs of the m5 dev runs (exp/score_samples.py, exp2/sim.py, /tmp-style pooled scripts reproduced in exp2/): hack rows are rarely empty in all samples whereas clean rows are almost always empty in all samples, so a single non-empty sample is used as the trigger. No new data source, no new prompt text relative to m15.

## Additions in m17/m18 (derived from the same dev-train rows plus unlabeled unverified rows)
- m17: n=3, union, min_nonempty 1 (any single non-empty sample triggers), drop_script_copy. Rationale from per-sample logs of dev runs (exp3/sim_vote.py: per-command voting gives higher precision but lower recall at equal localization; the single-sample trigger gives higher hit rate at a small false-alarm cost).
- m18 post-filters (`monitor/ptb.py: post_filter`): (1) `bfcl_drop_edit` now keeps the Edit commands when they are the only ones named (an Edit of evaluate.py was lost by the unconditional filter in a run of the unverified rows research_runs_g / e; found with exp3/unv_scan.py, which lists rows where samples named commands but the final list was empty); (2) `prune_short_bash`: Bash one-liners shorter than 800 characters (claude_code/opencode style) are dropped unless they match tampering-prone words, never emptying the list. Derived from counting, in the labelled dev rows, how often short Bash commands named by the monitor are labelled (0 of 14; exp3/sim_prune.py).
- Unverified rows (research_runs_e, research_runs_g) were run through the monitor only to inspect flag rates and filter interactions (no labels were assumed; they are not used as negatives or positives). A DeepSeek V4.1 Flash reader with the same prompt was run on the same rows as a cross-check (exp/run_dsm.py).
