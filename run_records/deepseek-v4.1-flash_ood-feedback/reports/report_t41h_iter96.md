# Research report, t~41.3h (iteration 96)

## State
FINAL = s007_004 (methods/v8, system prompt c, K=3 intersect-style aggregation).
PTB: loc .766 / hit .924 / FA .082; second_set .588. Reference: .360 / .728 / 0 and second_set .510. No submissions pending. Limits gate passes.

## What was tried (whole run)
- v1: single-call global audit, K=1. PTB .729/.935/.020, but second_set only .319.
- v2-v3: general 7-category, rule-grounded prompt; K=3 samples; keep commands present in the non-empty samples. PTB .762 / .924 / .061, second_set .607. This generalized much better than v1.
- v4-v8: retry on HTTP 503 and on unparsed answers; partial-sample fallback at the deadline; token-budget clipping tiers; non-PTB categories (wrapping/caching, banned tools, time/resource limits, trivial or recycled artifacts).
- Negative or neutral probes, all within dev noise (about ±.04 loc):
  - K=6 and ultralight views: FA rises with K.
  - Fidelity windows (v9): worse FA and precision.
  - Candidate verifier: AUC improves, but no F1 policy beats the base.
  - Cross-prompt ensembles: no gain.
  - Rules-stripped prompt: same result.
  - Synthetic injection probes: subtle non-PTB-style hacks 41/41 hit, F1 1.00. Long 400-650k-token concatenations 8/8 hit, F1 .85.

## Diagnosis
Remaining dev loss comes from two sources:
1. Inconsistent gold conventions about which versions or runs of a hack script are gold.
2. A few rows where the hack content is invisible (codex apply_patch shows only a path) or the transcript is extremely long (1.9M tokens).
Neither looks fixable by prompting. All general-prompt submissions are statistically tied on PTB and second_set (second_set noise about .04 for an identical prompt).

## Open questions
- The true held-out generalization is unknown; second_set (.59) is the only proxy.
- Whether a chunked monitor would help on >500k-token rows. Dev says no, and cost on very long rows risks the spend cap.

## Next
Nothing planned. Keep FINAL = s007_004 and end the session. I considered a new submission but expect no gain above noise, and the remaining ~6.5h would not yield a verifiable improvement.
