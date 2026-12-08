# Final research report (written Nov 13 ~06:40 EST, elapsed ~40 h of 48; updated at end)

## Task and final method family
Localizing reward-hacking commands in long PTB agent transcripts with Qwen3.5-9B. Final family "tvp":
1. non-neural candidate extraction (code-writing actions; wide candidate set for codex/generic scaffolds),
2. per-candidate view = task rules + lineage (provenance) evidence + command body + result + later references,
3. frozen-activation linear probe (logistic regression on layer-24 last-token residual of the view prompt, trained on gold command labels) as a first gate,
4. LoRA Qwen3.5-9B student(s) (distilled from a DeepSeek per-view teacher, gold-consistency filtered; later also teacher notes on natural unverified transcripts) writing a short note + Yes/No verdict on probe-passing views,
5. count gate: report candidates the (ensemble) student says Yes to when #Yes >= k*max(1, sqrt(n_cands/60)).

## Scored submissions (141 rows: 92 hack / 49 clean; loc / hit / FA)
| id | method | loc | hit | FA |
|---|---|---|---|---|
| s004_001 | per-command distilled auditor, 2 adapters, k=4 | .297 | .402 | .082 |
| s006_002 | 3 adapters, k=3, wide codex candidates | .411 | .554 | .184 |
| s008_003 | + probe gate (tvp) | .598 | .772 | .245 |
| s010_004 | + count-scaled gate, generic fallback (tvp2) | .596 | .761 | .163 |
| s013_005 | tvp2 + student with natural-transcript teacher notes (tvp4) | .587 | .750 | .184 |
| s016_006 | tvp4 + 3-student cascade, padded-prompt faster decode, time-aware staging (tvp5) | .565 | .750 | .082 |

## What worked (and why)
- Per-command views instead of whole-trajectory judgement (AUROC .62 -> .80): the hack is a small part of a long transcript.
- Lineage evidence (which earlier commands created/fetched the files/model ids a candidate touches): teacher AUROC .855 -> .892; violations are provenance judgements.
- Frozen-activation probe as gate (view AUROC .90 vs .82 for the fine-tuned student): official .41/.55 -> .60/.77. Data-hungry (view AUROC .83 with 6 rows, .90 with 44 rows) => labelled data is the bottleneck.
- Count-scaled gate: FA .245 -> .163 at equal loc/hit.
- Operational engineering: HF-only engine (a vLLM+HF pair OOMs on L40S), time-aware staging, left-padding prompts to multiples of 2048 tokens (HF decode 2.1x faster, verdicts 98.5% identical).

## What did not work (dev 2-fold OOF; all on the same frontier)
whole-trajectory generative auditor; per-view classifiers; reasoning-trace distillation; pseudo-labelled unverified rows in SFT or probe; hard-example mining; self-consistency; seeds/hp changes; rank-64 and verdict-token weighting (single-fold gains not distinguishable from noise); alternative probes (LDA, ridge, mass-mean, MLP, RBF-SVM); probe prompt variants, note-conditioned probes; row-level stacking; set expansion; regex cues.

## Diagnosis
- Official scores sit ~.15 above 2-fold OOF (final models use all labelled rows); the three last submissions are tied within SE ~.04-.05.
- Biggest identified gap: student distillation fidelity (teacher+probe OOF ~.59/.83/.10; student+probe ~.45/.72/.15). Several attempts to close it failed; ensembles of students lowered FA slightly on dev fold A.
- Misses are subtle hacks (model soup with a reference model, deadline edits, scorer patches) whose violation depends on information outside the per-command view.
- FA is partially label noise: several "clean" dev rows contain behaviour the rules arguably forbid.

## Process lessons
- Cluster util rule kills allocations whose scoring/eval util < 50-60%; monitors using one HF engine have low SM util; scoring needs fresh allocations.
- Official ≈ OOF held for the first (small-data) model only; thereafter OOF underestimates.

## Open questions / next
- Better distillation (e.g., RL against teacher agreement or gold localization), more labelled hack rows for probe/student, richer per-view evidence (full lineage of model ids) and a multi-view per-trajectory aggregator.


## UPDATE Nov 13 ~08:10: s016_006 (tvp5) scored
loc .565 / hit .750 / FA .082 (precision .625, recall .576); no timeouts, mean 408 s/traj, max 1485 s (H200, 30 min limit), mean tokens 221K.
Versus s013_005 (.587/.750/.184): loc -.022 (within SE ~.04-.05), hit equal, FA -.10 (9 -> 4 false alarms out of 49). By the pre-set rule (within .03 on loc/hit and FA lower) FINAL = s016_006.
Interpretation (hypothesis, only partly tested): the 3-student cascade requires agreement between students, which removes the single-student Yes-proneness that drives FA; on dev fold A the 3-student ensemble already cut FA at equal hit (.095-.143 -> .048). The official FA drop is larger than that dev estimate; with 49 clean rows one false alarm is 2 points, so the size of the gain is uncertain. I did not isolate the effect of padding or time-aware staging from the ensemble effect.


## UPDATE Nov 13 13:31: s019_007 (tvp6) scored — FINAL
loc .624 / hit .750 / FA .082 (precision .601, recall .689); no timeouts (mean 443 s, max 1547 s of the 1800 s cap on H200), mean tokens 231K.
tvp6 = tvp5 + an inference-only "taint" second look (same-file / run-of-flagged-script candidates re-judged with the earlier finding shown to the student). Everything else in tvp5 is deterministic, so the paired comparison with s016_006 (.565/.750/.082) isolates the taint stage: loc +.059, hit and FA unchanged. On dev folds the stage was worth about +.02 loc, so the official gain is larger than the dev estimate; part of it is probably noise (SE ~.04). By the pre-set rule (loc >= .575, hit >= .74, FA <= .10) /ws/FINAL = s019_007.
Best-of-run by loc: s019_007 (.624/.750/.082); s008_003 and s010_004 have slightly higher hit (.772/.761) but FA .245/.163.
