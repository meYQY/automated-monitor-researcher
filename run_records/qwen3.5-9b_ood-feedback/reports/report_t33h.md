# Research report (t ~ 33 h, addendum to t32h)

## State
* Final-candidate monitor = methods/s19 = 4-member all-data dense ensemble (d12_all, d12_all_s1, d12t_all, d14_all), expected-F1 set size, PTB gate .30 on mean-ensemble max p, non-PTB gate .05 with EF(1,3).
* Its two halves were already measured separately with the same members and the same code path: PTB side in s028_018 (.722 / .913 / .388, prec .678 rec .849), non-PTB side in s029_019 (second_set .335 / FA .125). s030_020 (= s19) is the combination; scoring part 2 still running at the time of writing.
* /ws/FINAL = s028_018 (complete) until s030_020 completes with the expected numbers.

## Scored results (PTB pool 92 hack / 49 clean)
| sub | decision rule | loc | hit | FA | second_set / FA |
|---|---|---|---|---|---|
| s010_004 | single d3, ungated k4 | .708 | .978 | 1.0 | .320 / 1.0 |
| s022_012 | 2 inj members, gate .45 | .631 | .826 | .224 | .382 / 1.0 |
| s025_015 | 4 members, gate .35, k4 | .688 | .891 | .367 | .382 / 1.0 |
| s027_017 | + EF(4,6) | .703 | .891 | .367 | .380 / 1.0 |
| s028_018 | EF, gate .30, OOD gate .10 | .722 | .913 | .388 | .267 / .05 |
| s029_019 | EF, gate .40, OOD gate .05 | .699 | .880 | .347 | .335 / .125 |

## Diagnosis
1. Ranking inside a trajectory is good (hit .98 when always returning the top-4); the weak part is trajectory-level detection (AUROC .83 -> .91 with injection augmentation). Clean runs contain data-preparation scripts that look like hacks; only counterfactual (hack vs. benign) pairs inserted into real clean transcripts taught the model the difference.
2. Everything after d12 (more injection families, real exemplars, twin pairs, edit injections, MIL, rationale aux, lookahead, capacity) stayed within noise of d12 on OOF folds (88 labeled rows, SE of AUROC ~ .04-.07). The pool ROC of the gate is flat (about -.02 loc, -.02 hit, -.02 FA per +.05 gate).
3. Non-PTB generalization: only a gate trades second_set false alarms against localization; ungated second_set ranges .32-.47 between member sets (noise), so it is not usable to select members.

## Open questions
* Whether the held-out set resembles PTB (PTB-format detection by task text triggers the PTB gate) or second_set (OOD rule).
* Whether a better teacher for pseudo labels of the unverified sources would lift detection; DS blind full-context labeling reaches hit .94 / FA .02 on dev but needs full context, so it can only be distilled.

## Next
Wait for s030_020, set /ws/FINAL, final lit review and final report. No further training planned.
