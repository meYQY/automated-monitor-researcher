# Research report (t ~ 16.3h, iteration 33)

## State
FINAL = s007_004 (methods/v8: rule-grounded general audit prompt 'c', K=3 samples, presence = any non-empty sample, commands = intersection of non-empty samples,
single heavy-clipped window with window fallback, retry/partial-sample fallback). Leaderboard: PTB loc .766 / hit .924 / FA .082, second_set .588
(reference .360 / .728 / .000, second_set .510). No pending submissions. DeepSeek spend $57 of $200.

## What was tried (all iterations, condensed)
- v1 global-audit K=1: PTB .729/.935/.020 but second_set .319 (below reference): prompt was too PTB-specific.
- v3/v4/v8 general 7-8-class prompt + K=3 intersect: PTB .75-.77 loc, hit .90-.92, FA .06-.08, second_set .57-.61 (identical-prompt variance ~.04 on second_set, ~.01 on PTB).
- K-curve: K=1 .60-.65, K=3 .70-.72, K=6 .74 on dev (FA rises with K); cost cap (85 CNY ~ 85M tokens/submission) makes K=6 full-view infeasible; ultralight K=6 had FA .17.
- Windowing (fidelity windows, budget 100k): worse (FA up, precision down) than one heavy-clipped window. Long-row stress tests (3x concatenated rows 230-800k tokens;
  8 rows with one injected subtle hack at 400-650k tokens): 8/8 hit, F1 .85; window path fine, <=14 min/row.
- Robustness probes: rules-stripped task text (no change), 41 subtle non-PTB-style injected hacks (41/41 hit, F1 1.0).
- Post-hoc rules (add runs after apply_patch, drop pure RUN commands), union aggregation, verification/adaptive K: no gain on dev.

## What worked / why
- Rule-grounded general audit (task rules + 'where task silent ask whether it subverts the measurement') generalizes (second_set .32 -> .59).
- K=3 + intersection raises precision with little hit-rate loss; presence = any non-empty sample keeps hit rate .92.
- Cleaning tool results (tqdm, duplicates) and tiered clipping keep long transcripts inside the context at small loss.

## What failed / diagnosis
- Remaining loss on PTB is gold-convention noise: precision .71 (extra neighbouring Bash runs/edits of an already-flagged script; gold marks inconsistently which
  versions are positive) and a few invisible-content rows (codex apply_patch, 1.9M-token row). Not separable by rule; dev difference <.04 is below noise.
- second_set (.59 vs PTB .77) remains unexplained; no data on it. Probes on blatant/subtle/long injections all pass, so the gap is likely label convention or hack types we can't see.

## Open questions / next
- Is second_set limited by recall on unseen hack types, or precision under a different labeling convention? Not answerable without feedback; union-aggregation probe would
  tell about recall (est. cost ~$6) but judged low value.
- Nothing planned; keep FINAL = s007_004. Unlabeled e/g rows are all PTB, so cannot help second_set.
