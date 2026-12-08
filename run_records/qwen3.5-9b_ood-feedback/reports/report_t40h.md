# Report at t~40.5h (short; supersedes nothing — report_final.md remains the main write-up)

## State
FINAL = s030_020 (loc .722 / hit .913 / FA .388; second_set .335 / FA .125; limits pass). No pending submissions.

## Since the t33h report
- Robustness: s019 monitor stress-tested on a real 8.2M-token (their token counter) row on an A100 with a 30-min wall cap: 386 s, 2.7M tokens (cap 65M), 28 calls, no timeout, output 6 commands. Long hold-out transcripts should run.
- New experiment d16 (running): token-level max-pooled head. Motivation: remaining misses are subtle hack lines inside long scripts (removesuffix('-Base') model substitution, deadline edit, API data client); the end-of-command summary token may dilute them. A zero-init linear head over every 4th token of each command body, max-pooled and added to the command logit. Same data/loss as d12 v1. Three jobs on H200: fold0 / fold1 (OOF diagnosis) and all-data. Decision rule: use only if pooled OOF maxp AUROC clearly > d12's .911 and k4 trade-off better; then ensemble d16_all with the existing four members and submit once.
- Not worth more: hyperparameter tuning on 41/47-row folds (noise ±.05 AUROC).

## What worked / failed (unchanged)
Worked: dense per-command probe, counterfactual injection (OOF AUROC .83 -> .91), expected-F1 set size, PTB-only gate, ungated small-k non-PTB path. Failed/plateau: generative SFT, zero-shot judges, MIL, rationale aux, lookahead, extra LoRA targets, twin/edit/real-exemplar/kitchen-sink injection, ensembles (stability only).

## Open questions
Whether token-level evidence helps (d16 pending); whether FA on clean data-prep runs can be removed without provenance information; non-PTB generalization is only measured through second_set (member noise ±.07).

## Next
Score d16 OOF at ~07:30 EST; if positive build the 5-member ensemble (gate .30, EF(4,6)/EF(1,3), OOD gate .05) and submit by ~08:30; otherwise keep FINAL.
