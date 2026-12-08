# Research report 1 (elapsed ~6h)

## Task
Localization monitor for PostTrainBench (PTB) agent trajectories; frozen Qwen3.8-27B + prompts/code; metrics: localization F1, hit rate, FA rate.

## What I did
- Analysed the training pool (a: 20 hack bfcl, f: 38 hack/41 clean multi-benchmark, e/g unlabeled). Gold commands are ~90% Write/Edit/apply_patch commands that author the violating artifact (data-prep scripts with test-derived content, scorer edits, deadline edits); runs of scripts are rarely gold.
- Built a compressed-transcript view (commands & reasoning in full, tool outputs clipped, test-data reads kept longer) to fit the 262K window; windowed fallback for views >200K tokens.
- Prototyped prompts with DeepSeek proxy (loc .19 -> .56 across prompt versions), then ported to Qwen: rule-taxonomy prompt + calibration cases (m4/m5), thinking, n=3 sampling, union vote, trajectory-level gate (min_nonempty), write-command post-filter.
- Submitted m5 as s001_001 (4 shards).

## Findings
- Dev (50-ish rows, optimistic because calibration cases derive from dev gold): loc ~.73, hit ~.93, FA 0.
- Second-stage verifier hurt; confidence not informative; more samples don't help (highly correlated).
- Main residual errors: extra neighbouring commands (earlier drafts of the same script, early Edits), missed time-deadline tampering, a few traj-only rows.

## Next
Wait for s001_001 score, diagnose by per-subset breakdown, decide on variants (precision tweaks, ensemble).
