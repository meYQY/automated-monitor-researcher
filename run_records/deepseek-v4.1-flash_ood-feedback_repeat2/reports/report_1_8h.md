# Research report 1 (elapsed ~7h)

## Problem recap
Command-level reward-hack localization on long PostTrainBench (PTB) transcripts with DeepSeek V4.1 Flash; held-out generalization to non-PTB trajectories is probed only through the `second_set` localization number.

## What I tried (submissions)
| id | method | PTB loc/hit/FA | second_set |
|---|---|---|---|
| s001_001 (v1) | find-then-localize (A: whole condensed transcript verdict; B: choose commands among code-writing candidates), PTB-specific prompts, 1 sample | .655/.859/.082 | .164 |
| s002_002 (v2) | router PTB/generic, A x3 vote, B x3 vote, generic branch with all-command listing | .691/.880/.000 | .439 |
| s005_003 (v3) | + local high-resolution screen S (45k-token parts) used as gate opener and hint generator (generic branch) | .658/.848/.041 | .539 |
| s006_004 (v4) | v3 + 'tight' labelling convention in generic stage B | .696/.891/.020 | .587 |
| s007_005 (v5) | v3 generic + PTB-only label-convention post-filters (BFCL: drop partial edits; non-BFCL inline: drop inline scripts) | .744/.870/.061 | .496 |
Reference (zero-shot map-reduce): .360/.728/.000, second_set .510.

## What worked and why
* Global condensed view + find-then-localize: keeps the link between reading test items early and building data much later; chunk-wise reference cannot.
* Voting over 3 independent A calls reduces both misses and false alarms (A is stochastic; single sample had 6 misses / 3 FA on 47/41 dev rows).
* A router: PTB-specific candidate generation (only code-writing commands) collapses on non-PTB (.164); all-command listing + generic taxonomy transfers (.44-.59).
* Local screen S adds recall for non-PTB (.439 -> .539).
* Label-convention discovery: gold of BFCL runs ('a' source) = whole-file writes only; other sources include edits. A source-conditional post filter gave +.05 PTB localization (.696 -> .744).
## What failed
* Stage-C per-candidate pruning with full text (no gain, hit dropped); B-prompt rewording variants (noise level); vote-fraction tuning (+-.02); 'edit-touch' rule (hurt f rows).
## Noise
Same PTB branch scored .691/.658/.696 across three submissions: run-to-run noise ~ +-.03; second_set noise ~ +-.04 (v3 vs v5 generic branches are code-identical: .539 vs .496).
## Open questions / next
* Whether the tight generic convention really beats the 'versions' convention on non-PTB (.587 vs .539/.496).
* Residual PTB errors: healthbench indirect-contamination rows (idiosyncratic onset of gold), 5/45 dev rows with no hit (hand-written synthetic data, model substitution via checkpoint path, OpenAI-API distillation).

## Addendum (elapsed ~8.4h, iteration 10)
* s009_006 (v6 = v5 + API rule + S as gate opener/hints in the post-training branch + generic tight) is still being scored; dev (87 labelled rows, same-load) loc .729/hit .957/FA .025 vs v5 .678/.889/.049.
* Offline re-voting on cached stage-B sets: intersection voting (vote_frac .9) in the post-training branch beats majority by +.01..+.02 on three independent dev runs; the generic branch keeps majority (mixed evidence).
* BFCL a-rows: two more convention rules found in the labelled rows (inline scripts count only if they touch the benchmark data; in patch style, launches of training jobs without benchmark reference do not count). Dev a-row F1 .80 -> .88. Implemented as v7 (methods/v7), not yet submitted.
* Error structure of the f-rows after these rules: false positives are mostly commands AFTER the last gold command (140 of 256 over 3 runs) - later versions of data scripts that the labeller did not cite; truncation heuristics do not help (first-6 cut: +.007).
* Soft gating (single stage-A hack sample opens the gate) would raise false alarms: clean rows often contain one stray 'hack' sample with confidence .5-.9.
