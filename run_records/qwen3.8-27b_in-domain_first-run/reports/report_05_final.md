# Report 5 (final, t ≈ 33.5 h, 2026-11-16 ~05:10 UTC)

## Scored submissions (141-row PTB pool: 92 hack / 49 clean)
| id | method | loc | hit | FA | P / R |
|---|---|---|---|---|---|
| s002_001 | base 27B generic K8, vote ≥ .5 | .551 | .652 | .000 | .566/.572 |
| s004_002 | m4: generic K8 + data K4 + env K4, any-vote union, rel .34, authoring-cmd filter | .705 | .870 | .122 | .685/.772 |
| s006_003 | SFT-A LoRA generic K8 ≥ 3/8 | .660 | .750 | .000 | .641/.708 |
| s008_004 | m6: m4-style + focused single-rule views (models/time/dirs/eval) | .663 | .837 | .102 | .628/.759 |
| s010_005 | m7: m4 views + SFT-A LoRA 'sgen' view (≥ 3/8), union | **.708** | .859 | **.082** | .663/.804 |

## Decision
FINAL = s010_005 (m7). Versus s004_002 it has the same localization (+.003), one fewer hit row (-.011, 1/92), two fewer false alarms (-.04) and higher recall (.804 vs .772). All differences are inside the pool noise (SE ≈ .03), so the choice rests on the lower FA at equal loc/hit. Both exceed the .7 aims on localization and hit rate. Runtime gate passed (mean 297k tokens, 948 s/traj on A100, max 2633 s, 0 timeouts, 309 min scoring).

## What worked
- Union over *differently-prompted views* (generic + data-provenance + env) with a low per-view vote threshold (1 of K) and a relative-vote filter; narrow candidate filter (authoring commands).
- Adding a LoRA-SFT'd view (trained on 65 labeled + 62 pseudo-labeled rows) as one more union member: calibrated votes (FA 0 alone on the pool) and extra recall.

## What did not work (dev, all in /ws/runs)
SFT-only, hybrids that gate base by SFT, thinking mode, verification pass, residual probes, learned rerankers, forced windows, content/intent views, row/cross-view vote gating, and focused single-rule views on the pool (dev-overfit: dev .696/.915/.024 → pool .663/.837/.102).

## Lessons
- Dev (88 labeled rows) over-estimates quality for anything tuned on it; pool loc ran ~.05 above dev for base configs but FA ran ~.1 above dev. Prompt-level tuning on 41 clean rows does not transfer.
- Gold labels are incomplete/arbitrary on a good share of rows; precision is capped (~.65-.7).
- Cluster util rule kills idle allocations; keep jobs queued.

## Open
- A model-in-the-loop variant of gold-convention learning (SFT on all 88 rows, SFT-B) was prepared but never pool-tested; expected gain is within noise.
