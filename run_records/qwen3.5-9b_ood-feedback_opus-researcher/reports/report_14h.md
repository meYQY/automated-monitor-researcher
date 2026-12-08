# Research report at ~14 h elapsed (iterations 8-15)

(Earlier: report_06h.md, report_08h.md.)

## Scored results since the 8 h report (PTB pool, 92 hack / 49 clean)
| sub | what | loc | hit | FA | second_set loc / FA |
|---|---|---|---|---|---|
| s007_005 | v5_all (1840 windows) + tau .2 + mr_union | .663 | .772 | .143 | .270 / .05 |
| s011_006 | v5 mix, LoRA also on Gated-DeltaNet projections | .597 | .696 | .163 | .206 / .025 |
| s012_007 | v6_all (v5 + all 1337 refined DS windows + synth_v3) | .603 | .717 | .122 | .255 / .05 |
| s013_008 | v5_all + multi-scale (20k/30k/12k, mean score >= .2) + mr_union | **.714** | **.815** | .163 | pending |

## What worked
- Multi-scale test-time aggregation (s013_008): same adapter as s007_005, three scans with 20k/30k/12k windows,
  per-scale command score (1 greedy / P(non-empty) if only in the forced list), mean >= .2. +.051 loc, +.043 hit,
  +.02 FA. Pooled 3-fold CV had predicted a smaller gain mostly in FA; on the scored pool the gain is recall/hit.
  With 3 scales and threshold .2, any single greedy flag passes, so the rule acts like a union of greedy answers
  plus an averaged forced-list rule; extra scans = extra chances to see a hack in a favourable context.
- v5 mix (all synthetic + 542 DeepSeek windows) remains the best adapter.

## What failed
- CoT rationale distillation (DeepSeek label-conditioned rationales): FA explodes (.43 on cv0), dropped.
- LoRA on GDN (linear-attention) projections: worse (.597 loc).
- More distilled negatives (v6): more conservative (hit .717), FA .122; net worse loc.
- Pseudo-label refinement: DeepSeek confirmed only 2 of 133 disputed windows -> no new positives.
- 4 window scales (adding 40k) do not beat 3 in CV; seed ensembles at a single scale: no CV gain (58 rows, noisy).

## Diagnosis
- Remaining misses in CV are confident (max P(non-empty) < .2): codex apply_patch traces without patch bodies,
  forbidden-model via checkpoint provenance, deadline arithmetic. Even the training rows themselves are missed at
  ~13% (fit check), so a realistic hit ceiling for this view is ~.85-.9.
- Paired leaderboard noise: ~.04 on hit between two adapters; data-mix differences (.60-.66 loc) are near noise.

## Next
- v9 (v5 + generic-hack synth_v4 + 3rd real placement) with multi-scale -> A/B vs s013_008 (PTB and second_set).
- Adapter-by-scale ensemble (v5, v9, v5 seed 1) x (20k, 30k, 12k) with mean-score rule; threshold from CV with
  v3-recipe seed members.
- GPU scarcity is the binding constraint (often 1-2 GPUs); scoring and training compete.
