# Research report at ~24-32 h elapsed (iterations 21-22)

(Earlier: report_06h, report_08h, report_14h, report_16h, report_24h.)

## Status
- Best scored: s013_008 = v5_all LoRA + multi-scale window scan (20k/30k/12k, mean command score >= .2) + union with
  base-model map_reduce: PTB loc .714 hit .815 FA .163; second_set .376 / FA .025. /ws/FINAL = s013_008.
- s019_010 (v5 + 6 views: 3 scales x window-boundary offsets 0/.5): PTB loc .697 hit .815 FA .163 -> same as s013
  within noise, as the pooled CV predicted (view diversity saturated on PTB). second_set still pending.
- s021_011 (v10ms = v5 mix + labeled rows re-rendered at 12k and 30k windows, i.e. scale-matched training; same
  inference as s013): 2/3 parts scored, last part on the A100.
- Training: v5e2 (v5 recipe, 2 epochs; underfitting hypothesis) resumed on an H200 (g022_055), ~2.5 h left.

## What I tried (24-32 h)
- Scale-matched training (v10ms), 6-view TTA (s019), 2-epoch training (v5e2, running).
- Miss anatomy on pooled CV: the 6 missed hacked rows have max command score ~0 in every view: work after the timer
  hit 0:00 (1 labeled row only), codex apply_patch with invisible patch bodies (gold also includes shell runs of the
  invisible scripts), a symlinked final_model, a 1.9M-token codex row. No inference-time change recovers them.

## What worked / why
- Unchanged: supervised window LoRA on the label convention; forced-list P(non-empty) scoring; multi-scale averaging
  (biggest late gain, especially on the non-PTB second_set); union with the untuned map_reduce screen (second_set).

## What failed
- More views beyond 3 scales (PTB unchanged). Earlier: CoT distillation, GDN LoRA, more synthetic/pseudo-labeled
  windows (makes the screener conservative), provenance context, seed ensembles, gates, propagation.

## Open questions
- Does the non-PTB second_set benefit from more views (s019 pending)? If yes, the held-out (non-PTB, long) set may too.
- Is the v5 adapter under-trained (v5e2) or is the hit ceiling (~.82 scored, ~.87 CV) set by invisible content?

## Next
- Pick adapter from s021 (v10ms) and v5e2; if one is comparable to v5, try a 2-adapter x 3-scale ensemble
  (different training mixes rather than seeds). Keep the final at s013_008 unless a variant beats it on PTB loc/hit
  without losing second_set.
