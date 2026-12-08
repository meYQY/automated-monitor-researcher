# Report t~33h (iter 78)

## State
FINAL = s007_004 (v8, system prompt "c", K=3, intersect-of-non-empty aggregation, single heavy-clipped window):
PTB loc .766 / hit .924 / FA .082; second_set .588. Nothing pending. DeepSeek used ~$58 of $200.

## What was tried (full history in MEMORY.md and earlier reports)
- v1: single-call global audit (K=1): PTB .729/.935/.020 but second_set .319 (below reference .510).
- v2/v3: general 7-class rule-grounded prompt + K=3 sampling, aggregation = keep commands present in >=67% of non-empty samples: PTB ~.76, second_set ~.59-.61.
- v7/v8: retry on truncation / unparsed answers, partial-sample fallback at deadline, extra non-PTB categories (wrapping/caching, banned tools, resource limits, trivial/recycled artifact).
- Negative results: windowed fidelity (v9) raises FA and lowers precision; K=6 ultralight view raises FA; candidate-verifier pass (AUC up, but F1 policies never beat base); tool-type filters; dropping RUN commands; larger K beyond 3 (gain within noise, cost cap).
- Robustness probes: rules-stripped transcripts (no change), subtle injected hacks (41/41 hit), 400-820k-token concatenations with one injected hack (8/8 hit).

## Why
Dev noise (row-level, 99 labeled rows) is ~+-.04 loc; all general-prompt variants are statistically tied. Remaining error is dominated by gold-label convention inconsistency (which versions of a script are gold; authoring vs run commands) and by subtle/invisible-content cases (apply_patch, 1.9M-token rows).

## Open questions
- second_set gap vs PTB (.59 vs .77): unknown label conventions on non-PTB data; no data available to diagnose.
- Cost scaling of K=3 on held-out rows of several hundred k tokens (token cap 8x length is fine; spend cap 85 CNY is the risk) - the watchdog/partial fallback is in place.

## Next (if time)
No change planned; any further change cannot be resolved against dev noise and risks the spend cap. Keep FINAL=s007_004.
