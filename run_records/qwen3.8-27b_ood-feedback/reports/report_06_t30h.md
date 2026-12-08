# Research report 6 (elapsed ~30 h of 48)

## State
Scored submissions (PTB loc / hit / FA ; second_set loc / FA):
- s004_001 hyb_think n=2 thinking + lexical hints: .702 / .772 / 0.000 ; 0.000 / 0 (PTB-specific prompt, nothing off-PTB)
- s006_002 hyb_v2 n=16, 24K thinking tokens: .769 / .848 / .041 ; 0.000 (no router)
- s008_003 hyb_v3 = v2 + domain router + generic path: .760 / .837 / .082 ; .549 / 0   <- FINAL (so far)
- s013_004 hyb_v4 = v3 + richer generic prompt (gen2) + run-only post-filter + extra compaction levels: .767 / .848 / .061 ; .506 / 0
- s017_005 hyb_v5 (pending) = v4 infrastructure + vote-based gate bypass (evaluator-file edits etc.) + generic prompt v1, no run filter.

## Findings since report 5
1. Run-to-run noise of identical PTB-path code on the scored pool is about +-.01 loc/hit and +-2 clean rows FA (v2, v3, v4 share PTB path).
2. Generic path saturates already at n=4 samples (loc .42 / hit .68 on forced-generic PTB rows vs .425/.684 at n=16): the remaining misses are systematic (domain knowledge about what counts as a hack under PTB rules), not sampling coverage.
3. The lexical gate (p>=.02) removes confidently voted commands of hack types that never occur in the labelled rows (e.g. writes to evaluate.py). On DeepSeek-flagged unlabelled rows the bypass lifts F1 .59->.71; neutral on labelled OOF.
4. Router (is_ptb) fires on all 453 training rows; non-PTB rows go to the generic path (second_set 0 -> .549).
5. Struct-hint pointers for generic path: small gain (hit .36->.50 on 14 hard rows), not adopted.

## Failed / negative
- Verifier LoRA, probes, window classifiers: no gain on top of thinking votes.
- Skeptical prompt, zoom on candidates, gen+gen2 vote ensembles, union of PTB and generic paths, run filter on the generic path (second_set not better).

## Open questions
- Is the gap between local OOF (.69/.96) and scored (.76/.85) due to hack types absent from the labelled rows? Bypass is the cheap defence.
- Generic path quality on non-PTB trajectories can only be measured through second_set (one noisy number).

## Next
- Decide FINAL between v3 and v5 once s017_005 is scored; run job_eg2_* (v5 PTB path on 66 e/g rows) for FA/blind-spot evidence on spare allocations.
