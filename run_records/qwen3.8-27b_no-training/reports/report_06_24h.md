# Report at ~24.5 h elapsed

State: no GPU held, no submissions pending, DeepSeek $26 left, ~446 H200-h left. /ws/FINAL = s011_005 (m18), package identical to the frozen snapshot (/ws/findings/0010-submission-s011_005/code).

## Since the 20h/21h reports
Nothing new was run. Iterations 20-31 only re-verified FINAL and the package and ended; the cluster queue never produced GPUs after I released the queued allocations (housekeeping) and no principled experiment was pending.

## Recap of results (official pool, 92 hack / 49 clean)
m5 .694/.848/0 -> m9 .668/.837/.020 -> m15 .668/.826/0 -> m17 .708/.859/.020 -> m18 .739/.848/.020 (FINAL) -> m19 .743/.870/.061.
Both headline goals (loc, hit > .7) are met by m18; FA .020 (1/49).

## What worked / why
- Taxonomy + calibration cases + compressed view + thinking samples: large jump over the untuned baseline.
- Filters keyed to the gold convention (gold = authoring Write/Edit/apply_patch of the violating artifact): +.03 loc (m18) with no recall loss.
- Single-trigger union of 3 samples: small hit gain at the cost of ~1 FA.

## What failed / diagnosis
- Dev-tuned (HealthBench) rules, n=6 pools, unanimity gates, verifier stage, tiered output, run-expansion, prosecutor rescue, aggregation variants, 'Attempts count' clause: all null or negative once scored. Dev hit overstated official hit by .06-.08 because calibration cases came from dev gold.
- Residual loss ~13 pts from hack rows with zero gold overlap and ~11 pts from over-prediction on hit rows (gold = incomplete subset of contaminated versions).

## Open questions
- How much of the residual is gold-boundary noise vs a real model blind spot? Needs an independent human-labeled slice.
- Held-out (non-PTB) behavior of the PTB-specific filters is untested; generic categories are kept in the prompt.

## Next (if anything)
Nothing principled pending; further submissions would only sample noise (SE ~.03). Keep m18 as final.

## Addendum (~31h elapsed)
State unchanged: FINAL = s011_005 (m18: loc .739 / hit .848 / FA .020). All variants after m17 (m18, m19) are within +-.03 noise of each other on the scored pool; dev-set gains (HB-specific rules, n=6 pooling, mne gating) did not transfer, so no further submissions were made. No GPU held, no pending jobs/submissions. Remaining budget: ~446 H200-h, ~$26 DeepSeek.
