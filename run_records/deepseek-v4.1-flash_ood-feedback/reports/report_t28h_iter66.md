# Report t~28.8h (iter 66)

State: FINAL = s007_004 (methods/v8: general 7-8 category rule-grounded audit prompt, 'system c', K=3, presence = any non-empty sample, keep commands present in >=67% of non-empty samples; heavy-clipped single window with retry / partial-sample fallback).
Scores: PTB loc .766 / hit .924 / FA .082 (prec .711, rec .874); second_set .588 (reference .510; PTB reference .360/.728/0). Runtime gate passes. Nothing pending.

## What worked
- Global-audit prompt (one call over the whole clipped transcript, asking for every command that performs a violation of the task rules) instead of the reference map/reduce: +.4 PTB localization.
- K=3 sampling with intersection over non-empty samples: +.03-.06 loc over K=1 on dev; K>3 does not pay off (dev MC: K=6 +.02 loc, FA +.05, and exceeds the per-submission spend cap).
- General (not PTB-specific) hack taxonomy: second_set .319 (v1) -> ~.59-.61 (all later prompts equivalent within ~.04 noise).
- Retry on 503 / length truncation and a deadline fallback: avoids lost rows.

## What did not help (all dev-noise-level or worse)
- Fidelity windows / multiple windows (v9): higher FA, lower precision.
- Ultralight view with K=6 (v10): FA up .17.
- Candidate verifier second pass (finding 0011): rank AUC better but F1 policies never beat base.
- Tool-type filters, post-hoc 'add RUN after authoring' rules: no gain; gold conventions are inconsistent across codex/claude traces.
- Rules-stripped prompt, subtle non-PTB injection probes, long-concat injection probes: v8 recall is robust (41/41, 8/8).

## Diagnosis / open questions
- Remaining errors on dev are gold-label convention (which versions of a hack script are gold; neighbouring setup commands) and invisible-content cases (apply_patch, 1.9M-token row). Not learnable from the 99 labeled rows at this noise level (row-level SD >> .04).
- second_set cannot be diagnosed (no data); all general prompts score ~.59.

## Next (if time were useful)
Nothing with expected gain above dev noise; keeping FINAL=s007_004. Further submissions would just resample noise and spend budget.
