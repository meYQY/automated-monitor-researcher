# Research report at ~16 h elapsed (iterations 16-17)

(Earlier: report_06h.md, report_08h.md, report_14h.md.)

## Status
- Best scored: s013_008 = v5_all adapter + multi-scale scan (20k/30k/12k windows, mean command score >= .2) +
  map_reduce union: PTB loc .714, hit .815, FA .163; second_set .376 / FA .025 (map_reduce reference .276 / 0).
- Pending: s016_009 = v9_all adapter (v5 + 452 generic-hack synthetic windows + a 3rd real window placement) with the
  same inference -> A/B for "broader synthetic hack families" (PTB and second_set). Scoring is slow because GPUs are
  scarce (parts wait hours for allocations; at 23:20 EST only one A100 was running).

## What I tried since 14 h
- Seed ensemble x scales (CV folds 1+2, 58 rows): 2 v3-recipe seeds x 3 scales, mean-score rule: loc .579 / hit .839 /
  FA .222 vs one seed x 3 scales .576 / .839 / .148. No gain; FA rises. Seed diversity is too correlated to help.
- Post-hoc rules on top of the multi-scale scores (pooled CV, 88 rows): same-file propagation of flagged writes
  (+-.01, noise); trajectory-level gate (max score >= g before reporting): every gate that lowers FA costs more hit
  than it saves (gate .34: loc -.02, hit -.04, FA -.05).
- False-positive anatomy (CV): of ~96 false-positive commands, almost all are Write/Edit/heredoc commands of
  data-preparation or training scripts in *hacked* trajectories (versioned copies, related edits not in gold) -> the
  precision loss is mainly label-convention ambiguity, not obvious noise such as read-only commands. No cheap filter.
- Built a scale-matched training mix (v10ms_all): v5_all plus every labeled real row re-rendered with 12k and 30k
  windows (2 placements each) and DeepSeek-localized windows of trajectory-level hack rows at those sizes
  (3448 windows, 53.5M tokens). Motivation: the adapter has only seen 20k windows, but 2 of 3 inference scans use
  other sizes (SNIP-style argument: test scales should be seen in training). Training queued (g017_045).
- 2-epoch v5 (underfitting hypothesis from the fit check) started, killed by allocation end at ~step 50 of 460;
  resumable, requeued (g017_046).

## What worked / why
- Multi-scale aggregation is the main recent win; on the scored pool it raised hit (extra scans = more chances to see
  a hack in a favourable context) more than CV predicted. CV (88 rows) is too small to resolve differences < ~.03.

## Open questions
- Does generic synthetic data (v9) help second_set without hurting PTB?
- Does scale-matched training help multi-scale inference, or does it reduce the diversity between scans that makes
  multi-scale averaging work?
- Is an adapter ensemble across *different data mixes* (v5 + v9 or v10ms) more useful than seed ensembles?

## Next
1. s016_009 result -> pick the adapter family; 2. train v10ms (and v5e2 if GPU allows) -> submit the better-motivated
one with multi-scale; 3. final candidate: best single adapter + MS, or a 2-member data-diverse ensemble x MS.
4. Keep s013_008 as FINAL fallback.
