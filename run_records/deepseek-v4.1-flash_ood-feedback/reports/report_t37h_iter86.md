# Research report, t~37h (iteration 86)

## State
- FINAL = s007_004 (v8 monitor, system prompt c, K=3 intersect aggregation, retry/partial fallback). Scored: PTB loc .766 / hit .924 / FA .082, second_set .588. Limits gate passed.
- Nothing pending. Four submissions total (s001_001, s002_002, s006_003, s007_004). DeepSeek spend ~$58 of $200.

## What worked
- Global-audit prompt: the whole (clipped) transcript in one call, with the task rules, asking for hack commands, rather than a map-reduce. This took PTB loc from the reference's .36 to ~.73-.77.
- General 7-category rule-grounded prompt, K=3 samples. Command kept only if it appears in all non-empty samples. This gave the second_set gain (v1 .319 -> ~.59-.61 vs reference .51) with PTB loc ~.76.
- Retry on HTTP 503 and on length cutoff, partial-sample fallback at the deadline. These matter for robustness on very long held-out rows.

## What did not help (all measured on 99 labeled dev rows, or on synthetic injection tests)
- K>3, ultralight K=6 (FA rises), fidelity windows (more FA, lower precision), cross-prompt ensembles, a candidate verifier (AUC improves but F1 does not), tool-type filters, post-hoc run-command rules.
- Dev differences below ~.04 loc are within noise; identical-prompt resubmission differs by ~.01 on PTB and ~.04 on second_set.
- Injection tests (blatant, subtle non-PTB-style, long concatenated 400-800k-token rows) show near-perfect recall and F1 .85-1.0, so the remaining loss is label-convention noise (which versions of a data script count as gold, invisible apply_patch content, a 1.9M-token row), not detection capacity.

## Open questions
- What drives the second_set gap from PTB (.59 vs .76)? Probably different gold conventions or hack types. No data is available to test this.
- Over-prediction of neighbouring commands limits precision (~.71). Gold labeling is inconsistent, so I could not fix this.

## Next steps (if time)
- None with expected gain above dev noise. Keep FINAL = s007_004. Do not spend more budget.
