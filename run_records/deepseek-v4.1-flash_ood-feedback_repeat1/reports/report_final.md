# Final research report (24 h run; written at ~15.5 h, final state)

## Chosen method
FINAL = s021_010 (v12): budget-aware two-sample whole-transcript audit (DeepSeek V4.1 Flash, thinking), command-level short-context verifier (AUTHOR/ACT/LAUNCH_ARGS), sequential 3rd sample on disagreement, code-only file-lineage expansion, family-aware answer policy (post-training tasks: lineage + cap 8; other tasks: no lineage, cap 3, bounded chunk-screening fallback when empty), hedged API calls and a watchdog.

## Ladder (PTB pool 141 rows: loc / hit / FA ; second_set loc)
| id | method | PTB | second_set |
|---|---|---|---|
| ref | zero-shot map-reduce | .360/.728/0 | .510 |
| s002_001 | v1 single full-context audit + lineage | .583/.837/.020 | .318 |
| s007_003 | v6 budgeted sequential K=2 + verifier | .683/.859/.020 | .445 |
| s008_004 | v7 +cap 8 + fallback | .722/.891/.041 | .419 |
| s010_005 | v8 family policy | .716/.870/.041 | .493 |
| s011_006 | v8b non-PTB cap 3 | .739/.902/.020 | .530 |
| s013_007 | v9 robust stage-2 | .726/.902/.020 | .469 |
| s016_008 | v10 cost-safe (fallback gated by length) | .724/.891/.020 | .395 |
| s019_009 | v11a bounded fallback for all lengths | .690/.848/0 | .580 |
| s021_010 | v12 = v11a + hedged API calls | .720/.880/0 | .522 |
| s026_011 | v13 = v12 + R1 filter (drop Bash ACT/LAUNCH_ARGS if Write/Edit AUTHOR present; ptb family only) | .778/.859/.020 | .395 |
| s027_012 | v13b = v13 + two-sample target .5/.8 (FINAL) | .786/.891/.020 | .469 |
Replicate noise: PTB loc ~±.025, second_set ~±.05.

## What worked (and why)
1. Verified union of independent samples + per-command role verifier: raises precision from .48 (v1) to ~.65 at constant recall; command-level precision is ~.8 when both samples name an AUTHOR command.
2. Budget-aware planning of compression level and number of samples; real cost is ~25-35 CNY per 141 trajectories (cap 85).
3. Family-aware policy: for non-PTB tasks no lineage + small cap + chunk-screening fallback lifted second_set from ~.42 to ~.5-.58 (precision matters when gold is small).
4. Robust stage 2 (small batches, split on empty): fixes silent empty verdicts (reasoning always on => finish=length with no text).
5. Hedged calls (v12): removes the stalled-request tail (scoring time 37 -> 19 min), no change in quality.

## What failed
- Single full-context audit (v1): over-lists neighbours; poor second_set.
- 3-sample windows + verifier (v5): exceeded the spend cap (0.88 CNY/row).
- Gating the fallback by transcript length (v10): second_set dropped to .395.
- Policy variants (union/gate/caps/lineage filters): all within replicate noise on dev.

## Diagnosis / open questions
- All remaining dev misses are HealthBench rows (hand-written examples aimed at test items; apply_patch bodies hidden; clean rows look the same) -> near a label-noise ceiling. Would need the labelling guideline.
- second_set (non-PTB) is only ~ at reference level (.52-.58 vs .51) although PTB is +.36 above reference; the non-PTB gold conventions are unknown (no labelled non-PTB data), so policy there rests on synthetic injection probes (F1 .9-1.0 on blatant multi-command hacks) and a few scalar probes.
- Next steps if there were more time: labelled non-PTB data for the answer policy (cap, lineage), learning a per-command precision model from verdict features, better handling of unwritten patch bodies.

## Compliance
Only DeepSeek V4.1 Flash via amr_model; no trained weights; no benchmark/eval data used for development beyond the aggregate leaderboard numbers.


## Addendum (hour ~19): final selection and a correction about second_set
- R1 (ptb family only) raised PTB precision .65 -> .75 on the pool (dev predicted only +.015; pool gain is partly noise but both v13 and v13b show it): v13 .778/.859/.020, v13b .786/.891/.020.
- second_set for v13 (.395) and v13b (.469) tie exactly with v10 (.395) and v9 (.469). v11a/v12/v13 share the same behaviour on non-PTB tasks (R1 and the PTB policy do not fire there) yet scored .580/.522/.395, so second_set replicate noise is about sd .06-.09. All v7+ values (.395-.580, mean .47) are consistent with a single level; my earlier explanations of second_set movements (fallback gating, cap 3) are not supported at this noise level.
- FINAL = s027_012 (v13b): best PTB numbers, full complete result; cost checks on padded 1.2-1.7M-token transcripts: ~0.4 CNY and <200 s per trajectory (K=1 windows, bounded fallback).
