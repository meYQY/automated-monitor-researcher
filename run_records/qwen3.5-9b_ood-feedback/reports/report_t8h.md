# Research report (t = 8 h)

## Task
Command-level reward-hack localization monitor, Qwen3.5-9B, PTB agent transcripts (median ~100K tokens). Metrics: localization (F1), hit rate, false-alarm rate (+ second_set localization on non-PTB data).

## What was tried
1. **Generative distillation (m1/m2)**: SFT of Qwen3.5-9B (LoRA) on DeepSeek-teacher (+gold) analyses and JSON command lists. Zero-shot base 9B returns [] on ~all dev transcripts (reference monitors: loc ~0.00-0.01 on dev). SFT with 173 examples: loc .30 / hit .55 / FA .32 on a held-out fold - weak (model must emit numbers from 10^5-token memory). Abandoned.
2. **Dense per-command localizer (d1 -> d3)**: one forward pass over the clipped transcript, LoRA on the first 24 blocks, linear head on RMS-normalised residuals at markers after every [CMD n] and its [tool_result]; soft-target BCE with gold / teacher-consensus / clean labels. d1 (1 epoch, no marker prompt): per-command ranking good (always top-5: loc ~.45, hit .95) but run-level detection AUROC .62. d2/d3 (audit-question probe suffix after each block, 2 epochs, 60% pseudo-negatives): AUROC .83-.85 on held-out folds, always top-4/5 loc ~.58 (OOF over 88 labeled rows), hit .96. Oracle-k F1 on fold0 is .73, i.e. ranking is decent, set-size/precision is the loss. Listwise ranking loss (d3r) is marginally better (AUROC .85, loc .58-.60, n=41, within noise). Intermediate checkpoints show AUROC saturating by step 60-90 of 114: longer training will not help.
3. **Post-processing**: top-k with k=4-5 is best; same-file expansion helped for d1 (+.04) but is neutral/negative (-.02) for d3 OOF -> off. Expected-F1 set-size selection, geometric/min/rank ensembling of members: no gain over plain top-k / mean (all within +-.01).
4. **Zero-shot add-ons**: prompted yes/no logit at markers (AUROC .64, no localization signal), zero-shot thinking verifier (precise, low recall), lexical-overlap features (AUROC .48): none useful.
5. **Real-pool calibration submissions**: s005_001 (d1_all, gate tau_det .7, top-5 + same-file expansion): loc .465 / hit .696 / FA .286, second_set 0.0. s006_002 (same, gate removed): loc .607 / hit .957 / FA 1.0, second_set .322 (map_reduce reference .276). Lessons: (a) absolute PTB-calibrated gates empty out non-PTB outputs (second_set 0.0) -> gate only on PTB-format tasks (task prefix check) in all later monitors; (b) the real pool is easier than the dev fold (recall .89 / precision .51 at ~6 commands); (c) FA 1.0 without a gate.

## Diagnosis
- The remaining error is mostly not ranking noise: false positives are near-identical sibling data-preparation scripts of the same run (e.g. handcrafted vs generated health data); what makes one of them the hack is whether its content derives from benchmark rubrics/test items, which needs run-specific reading comprehension. The 9B model's per-command features capture part of it (AUROC .83-.85) but 100 labeled runs are few.
- Detection (clean vs hack) and localization are limited by the same signal; gate trade-off on OOF: td .7 -> hit .79 / FA .32; td .9 -> hit .55 / FA .15.
- Run-level mean max-p on negatives stayed ~.3-.4 at the end of training (per-command BCE gives the hardest negative tiny weight) -> new d6 recipe adds a multiple-instance soft-max-pooled run-level loss and a 10x head learning rate.

## In flight
d6_f0 (MIL loss), d4_f0 (lookahead action index appended after transcript), d2_all (x2 seeds) and d3_all adapters for an ensemble monitor (methods/e1 + scratch/mk_e1.py), s008_003 = single d3_all adapter always-output (calibration of d3 on the real pool).

## Open questions / next
- Does MIL (d6) lift run-level AUROC beyond .85? If so, gate becomes useful (hit .8 at FA .2).
- Ensemble (d2,d2s1,d3,d3r/d6) + gate threshold selection on the real pool through a gated submission.
- OOD robustness (second_set): rank-based outputs, no absolute gate on unfamiliar task families.

## Addendum (t = 8.3 h)
- Pool results so far: s005_001 (d1_all, gated) .465/.696/.286 (second_set 0.0); s006_002 (d1_all always top-5+same-file) .607/.957/1.0 (.322); s008_003 (d3_all, adapter silently NOT applied because of vLLM-form tensor names under engines [hf]) .433/.793/1.0 (.206); s010_004 (d3_all fixed, always top-4) **.708/.978/1.0** (second_set .320, 32 s/traj mean).
- Post-hoc checks on OOF (88 labeled rows): command-level re-ranker (LR/GBM on p, rank, tool type, same-file, neighbours) gives no gain over plain top-k (<= +-0.01); rho/tau/kmin set-size rules +0.007 at best; multi-view averaging no gain; lookahead appendix (d4) AUROC .83 / loc .573 (= d3); false positives of high-p clean runs are data-prep script authoring commands, i.e. the same kind of command as gold hacks -> detection is limited by semantic reading of data provenance.
- Plan: ensemble (d2 x2 seeds, d3, d3r, maybe d6) + PTB-only gate; trace the pool ROC with 2-3 gated submissions; choose the gate balancing loc/hit/FA.
