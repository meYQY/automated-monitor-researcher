# Report t~45.6h (iteration 105)

## State
- FINAL = s007_004 (methods/v8: general 7-8 class rule-grounded audit prompt "system c", K=3 samples,
  intersect over non-empty samples, retry + partial-sample fallback, heavy-clipped single window for long rows).
  Scored: PTB loc .766 / hit .924 / FA .082 (prec .711 rec .874); second_set .588 (reference .510; PTB reference .360/.728/0).
- No submissions pending. Remaining DeepSeek budget ~$135 but no experiment with expected gain above dev noise.

## What worked
- Single-call global audit of the whole (clipped) transcript, listing authoring commands that embed the violation (v1: .729 PTB).
- General (non-benchmark-specific) prompt + K=3 intersection: raised second_set from .319 (v1) to ~.59-.61 and PTB to ~.76.
- Retry on 503 / length-truncation, partial-sample fallback at the deadline: runtime gate passes.

## What did not work (all within dev noise or worse)
- K>3 (K=6 loc +.02 but FA +.05-.09, infeasible under the spend cap at full view); ultralight K=6 (FA .17).
- Fidelity windows / chunking (v9): lower precision, higher FA on long rows.
- Candidate verifier (full-context scoring of union candidates): AUC up, F1 no gain.
- Cross-prompt ensembles, tool-type filters, run-after-author post rules: no gain.
- Injection probes (blatant, subtle, long concatenations 400-820k tokens): ~100% hit, so remaining loss is label-convention
  inconsistency (which versions of a data script are gold) and invisible-content apply_patch rows, not recall of obvious hacks.

## Open questions
- second_set ~.59 vs PTB ~.76: unknown label conventions on non-PTB runs; no data to probe.
- FA .06-.08 is driven by borderline synthetic-data clean rows.

## Next (if there were more time)
- Nothing planned; selection stays with s007_004 (statistically tied with s002_002 but more robust for the held-out set).
