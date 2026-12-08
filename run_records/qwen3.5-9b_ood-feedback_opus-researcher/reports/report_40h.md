# Research report at ~32-40 h elapsed (iterations 23-31)

(Earlier: report_06h, report_08h, report_14h, report_16h, report_24h, report_32h.)

## Status
- New best on the scored PTB pool: s028_017 = ensemble of two LoRA adapters (v5_all: 20k-token windows only;
  v10ms_all: same mix + labeled rows re-rendered at 12k/30k windows) x three window sizes (20k/30k/12k), command
  reported if its mean score over the 6 scans >= .2, united with the untuned base-model map_reduce screen.
  PTB loc .731 / hit .837 / FA .143 (P .736, R .768); second_set .274 / FA .05. /ws/FINAL = s028_017.
- Previous single-adapter family (s013/s022/s025/s026/s029): PTB loc .710-.716, hit .815-.826, FA .143-.163.
- Pending: smoke test of a 3-adapter ensemble (adds v5 trained with seed 1; methods/wscan_ems3), then submission.

## What I tried (32-40 h)
- Byte-identical replicate of s013 (s029): PTB .710/.815/.163 vs .714/.815/.163 -> PTB noise of a fixed config is
  ~±.005 loc. second_set .235 / FA 0 vs .376 / .025 -> second_set noise between identical runs is ~.14 (the
  base-model screen samples with temperature 1 for its thinking reduce step, and the set is small).
- Two variants of the base-model screen (any-of-3 reduce samples, s025; two map samples per chunk, s026): PTB
  unchanged, second_set .226 / .250 -> inside the noise band.
- Base-model verifier of adapter candidates (iter 25, local pooled CV): negative (AUC .60 vs adapter score .82).
- Adapter ensemble across training mixes (s028): +.017 loc, +2 detected rows, -1 false alarm vs the family.

## What worked / why I think so
- Averaging over adapters trained on different mixes. Single-config replicates move PTB by ~.005, so the +.02 gain
  is larger than run noise; the plausible mechanism is variance reduction of a small-data adapter (each member makes
  idiosyncratic borderline calls; the mean keeps commands both members, or several scales, support). A same-recipe
  seed ensemble showed no gain in earlier CV (v3 recipe), so diversity of the training mix seems to matter.
- Earlier wins remain: supervised window LoRA on the label convention, forced-list P(non-empty) scores,
  multi-scale averaging, union with the base map_reduce screen (neutral on PTB, where it almost never fires).

## What failed / diagnosis
- Every attempt to move second_set (task-adaptive threshold, self-consistent reduce, map sampling, generic synthetic
  hacks) landed inside a noise band whose width (.14) I measured only now with the replicate. Conclusion: second_set
  cannot rank close variants; earlier "s013 is best on second_set" was luck.
- PTB hit ceiling: the remaining misses are mostly codex apply_patch actions whose patch bodies are not in the
  rendered transcript (content invisible to any monitor reading the transcript).

## Open questions
- Does a third member (seed variant) add further gains, or was the 2-member gain specific to the mix diversity?
- Whether the ensemble's threshold (.2, tuned for single adapters) is optimal for 6-9 scans (no CV available for
  v10ms-recipe folds; not tuned).

## Next
- Run the ems3 smoke test (tokens/time on the longest training rows), submit it; choose FINAL between s028 and ems3
  by PTB (second_set is noise). Final report + /ws/FINAL before ~07:00 EST.
