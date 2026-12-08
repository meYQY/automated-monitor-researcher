# Research report 4 (elapsed ~15h) - final state

## Final choice
/ws/FINAL = s013_008 (v10): PTB loc .759 / hit .870 / FA .061, second_set .625 (a lucky draw: same generic code scored .523 in s016_010), 0 timeouts, mean 153k tokens/row, max 405 s, wall cap 1350 s.

## What was done since report 3
- s016_010 (v12 = v10 + 'lineage cut' on non-BFCL rows): PTB .706/.815/.041, second_set .523. The lineage hypothesis was derived on ~40 dev rows (+.02..+.05 paired offline) but removed true gold on the scored pool (hit -5 rows, recall -.075). REJECTED. Lesson: rules that delete predictions, derived from a small labelled dev set, are overfit-prone; the only dev-derived rule that transferred (BFCL: drop edits of violating scripts, +.05 official) was a sharp structural source convention (27/28 edits excluded in 'a' rows).
- s017_011 (v13 = v10 + gen_force full, i.e. generic branch always runs stage B even when the gate is closed): PTB .773/.891/.020 (PTB branch identical to v10 -> run-to-run noise sample), second_set .553. Within noise of the tight-convention runs (.587/.573/.625/.523, mean .577) => generic gate misses are NOT what limits second_set localization; the gate is saturated. (On PTB dev, forcing makes FA .95, so it would never be a final choice.)

## Noise calibration (important for interpreting every probe)
Same PTB branch, five runs: loc .773/.759/.754/.773/(v13 .773) -> SD ~.01; hit .87-.89; FA .02-.06.
Same generic branch (tight), four runs: second_set .587/.573/.625/.523 -> SD ~.04. Differences < .08 on second_set cannot be resolved by a single probe.

## Convention ranking on second_set (generic branch)
tight (violating write + directly related versions/edits) mean .577 > versions .52 > minimal .506 ~ reference .510 > v2 (.439) > v1 PTB-only (.164).

## Open questions / next
- Second-set gold convention is only observable through noisy aggregate scores; PTB gold has labeler idiosyncrasies (HealthBench rows ~.48 F1) that no content rule fixed.
- Rule-violation hacks without code content (time overrun, symlink to /tmp) are the main hit misses on PTB.
- Possible future: few-shot exemplars of gold conventions with cross-fitting; calibrated cost-aware use of the S screen in the PTB branch (always-S gave dev .729/.957 but doubles cost).
