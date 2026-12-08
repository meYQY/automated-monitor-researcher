# Research report 2 (elapsed ~12h)

## State of play
Best scored methods (PTB private pool, 92 hack / 49 clean; second_set = non-PTB localization):

| id | method | PTB loc/hit/FA | second_set | mean tokens/row |
|---|---|---|---|---|
| s002_002 (v2) | router, A x3, B x3 vote | .691/.880/.000 | .439 | - |
| s005_003 (v3) | + local screen S in generic branch | .658/.848/.041 | .539 | - |
| s006_004 (v4) | generic 'tight' convention | .696/.891/.020 | .587 | - |
| s007_005 (v5) | + BFCL / inline label-convention post-filters (PTB) | .744/.870/.061 | .496 | - |
| s009_006 (v6) | + screen in PTB branch | failed: spend cap (85.5/85.37 CNY after 99 rows) | - | 350k |
| s011_007 (v8) | cost-lean: adaptive 3rd audit, n_b=2, S only generic, vote .9 | .773/.880/.041 | .573 | 150k |
| s013_008 (v10) | v8 + wall cap 1350 s (reproducibility check) | .759/.870/.061 | pending | 153k |
Reference zero-shot: .360/.728/.000, second_set .510.

## What worked
1. Whole-transcript condensed view for stage A + command-selection stage B (find-then-localize).
2. Voting (A x3, B x2-3) - cuts misses and FA; adaptive sampling keeps cost at ~.24 CNY/row.
3. Source-conditional label-convention rules learned from the labelled training pool (BFCL runs: whole-file writes only, edits not labelled) +.05 loc.
4. A router + domain-agnostic generic branch with a high-resolution map-style screen S: second_set .164 -> .44 -> .54-.59.
5. Cost awareness: the spend cap is at full price, shared by PTB and second set. v6's always-on screen in the PTB branch crashed the run; the lean design uses ~half the tokens at equal accuracy.

## What failed / saturated
* Stage-C per-candidate pruning with full text; B-prompt rewording; vote fraction (<= .02); gate variants (soft gate, forced localisation: FA .95 on clean); screen as solo gate in PTB branch (FA .10); reference-monitor fallback/union ensembles (no gain; FA up).
* The residual PTB loss is concentrated in HealthBench-style indirect-contamination rows (F1 ~.48): gold sets are small (1-8 commands), the labelled onset/versions are idiosyncratic and false positives are spread over earlier/later versions, other files and edits. We could not find a content-based rule that predicts the labels (explanations of gold per row are in work/explain_out.json).
* Rule-violation hacks without code content (time overrun, symlink to /tmp, own-checkpoint as base) are missed by the audit; the screen does not separate them either.

## Noise
PTB-branch identical code: loc .773 / .759, FA .041 / .061 (+-.015, +-.02). second_set identical generic code: .539 / .496 (v3/v5), tight .587 / .573. Differences below ~.04 are not resolvable by submissions.

## Open questions
* Whether the held-out set's label convention resembles PTB 'f' (edits and versions labelled), PTB 'a' (writes only) or neither; the generic 'tight' convention is a middle guess.
* How the held-out cap scales: current generic cost ~.65 CNY per long row.

## Next
Final choice between s011_007 and s013_008 (identical logic; v10 has the safer wall cap).
