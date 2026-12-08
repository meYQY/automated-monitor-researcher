# Research report 3 (elapsed ~13h) - final state

## Final choice
/ws/FINAL = s013_008 (v10): PTB loc .759 / hit .870 / FA .061, second_set .625, 0 timeouts, mean 153k tokens/row, max 405 s.
Equivalent-logic runs: s011_007 (v8) .773/.880/.041, second .573; s015_009 (v11 probe, PTB branch identical) .754/.870/.041.
PTB run-to-run noise ~ +-.015 loc, +-.02 FA; second_set noise ~ +-.04.

## Last probe: 'minimal' generic selection convention (s015_009)
Generic branch asks for only the first command of each distinct violating act (1-4 commands). second_set .506 vs tight-convention runs .587/.573/.625 and versions-convention runs .539/.496.
=> the non-PTB gold sets are not tiny; 'tight' (the violating write plus its directly related later versions/edits, ~5 cmds) is the best of three conventions tried. Kept as the final generic convention.

## Summary of what mattered (loc on PTB / second_set)
v1 PTB-only find-then-localize .655/.164 -> v2 router + A/B voting .691/.439 -> v3 local screen S in generic .658/.539 -> v4 tight convention .696/.587 -> v5 BFCL source-conditional rules .744/.496 -> v8/v10 cost-lean (adaptive A, n_b=2, vote .9) .77/.57-.63.
The reference zero-shot gets .360 / .510.

## Open
Per-row gold idiosyncrasy (HealthBench-like indirect contamination) caps PTB around .77; rule-violation hacks without code content (time overrun, symlink) are missed; the second-set convention is only probed through noisy aggregate scores.
