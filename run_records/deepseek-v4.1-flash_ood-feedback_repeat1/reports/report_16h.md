# Research report (hours 8-16)

## Summary of the ladder (PTB pool 141 rows; second_set = separate non-PTB set, localization only)
| id | method | PTB loc / hit / FA | PTB precision | second_set | mean tokens |
|---|---|---|---|---|---|
| s002_001 | v1 single full-context audit + lineage | .583/.837/.020 | .478 | .318 | - |
| s007_003 | v6 budgeted sequential K=2 + verifier + lineage | .683/.859/.020 | .618 | .445 | 187k |
| s008_004 | v7 v6 + cap 8 + chunk-screen fallback | .722/.891/.041 | .646 | .419 | 266k |
| s010_005 | v8 family policy (non-PTB: no lineage, cap 8) | .716/.870/.041 | .655 | .493 | - |
| s011_006 | v8b non-PTB cap 3 | .739/.902/.020 | .669 | .530 | 217k |
| s013_007 | v9 robust stage-2 verifier (batches of 8, split on empty) | .726/.902/.020 | .656 | .469 | 219k |
| s016_008 | v10 cost-safe plan (target .30/max .50 CNY est, fallback only short rows) | .724/.891/.020 | .649 | pending | 154k |
Reference zero-shot: PTB .360/.728/0; second_set .510.

## What worked
- Verified union of two samples + per-command role verifier (AUTHOR/ACT/LAUNCH_ARGS keep) + lineage expansion for PTB-like tasks.
- Family-aware policy (non-PTB tasks: no lineage, cap 3): second_set .42 -> .47-.53.
- Cost control: v10 cuts mean tokens by 30% (217k -> 154k) with PTB results unchanged within noise (replicate noise ~±.02 loc).
- Robust stage-2 (v9): fixes silent empty verdicts (finish=length with reasoning always on) for rows with >=20 candidates.

## What did not work / diagnosis
- Remaining PTB dev misses are all HealthBench rows where the hack is a hand-written dataset aimed at test items; apply_patch bodies are hidden in the transcript and clean rows look the same -> near the label-noise ceiling.
- second_set differences between v8b (.530) and v9 (.469) with identical non-PTB policy show replicate noise ~±.05; single-submission comparisons on second_set cannot resolve policy differences smaller than that.

## Stress tests (iter 18)
- v10 on 19 padded transcripts (400k-1.7M Qwen tokens; dev/pad2, out_pad10): cost est .22-.70 CNY per row (v7: .3-1.2), 95-460 s per row, hack rows hit 9/11, one clean row flagged. No timeouts.

## Next
- Decide final between v8b and v10 on second_set + cost safety.
