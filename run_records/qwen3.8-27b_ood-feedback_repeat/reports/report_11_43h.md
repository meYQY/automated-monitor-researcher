# Report 11 (elapsed ~43 h; wall clock 05:10 UTC Nov 26)

## Scoreboard (PTB loc/hit/FA | second_set loc/FA)
| id | method | PTB | second_set |
|---|---|---|---|
| s001_001 | v2z single prompt, heavy PTB filter everywhere | .726/.804/.102 | 0.000/0 |
| s005_002 | v6 generic prompt, robust filter | .729/.826/.061 | .237/.025 |
| s006_003 | v7 prompts A+B pooled (12 votes), tau .25, MR fallback | .763/.880/.102 | .259/0 |
| s009_004 | v8 = v7 + task-adaptive non-PTB path (no filter) | .790/.902/.122 | .272/.025 |
| s010_005 | v9 = v8 + guarded family filter on non-PTB path | .753/.870/.122 | .310/0 |
| s018_006 | v11 = v8 with 2-of-12 acceptance | .774/.913/.122 | .257/.025 |
| s028_007 | v12 = v11 + guarded filter on non-PTB path | pending | pending |
| (map_reduce ref) | | | .265/0 |

## Interpretation
- PTB path is the same code in v7-v9 (v7/v8/v9 replicate noise ~±.04 loc, ±.03 hit). Real gains: the first pooling of two prompt wordings (v6 -> v7) and robust handling of unknown tool vocabularies (second_set 0 -> .24).
- second_set stays in the band .24-.31; the single best (v9, .310) is the variant with the guarded family filter on the non-PTB path; the 2-of-12 acceptance (v11) did not raise second_set (.257), but raised PTB hit slightly (.913, within noise).
- Selection among v8/v9/v11 is mostly noise-limited. Because the held-out evaluation is described as long non-PTB-like ML-research trajectories, I weight second_set at least as much as PTB; v9 has the best second_set at a PTB cost that is replicate noise.

## What I would do next (given more time)
- Replicate scoring to reduce noise in selecting thresholds; run v12 on the second_set to see whether the filter + 2-of-12 acceptance combine.
- A trained component only helps with more command-level labels; with 99 labelled rows zero-shot thinking + voting beats LoRA SFT.
