# Research report, t~24.6h (iteration 57)

## State
- Final choice: s007_004 (methods/v8, system prompt "c", K=3 samples, aggregate = any non-empty sample, keep commands present in >=67% of non-empty samples).
  PTB loc .766 / hit .924 / FA .082; second_set .588. Runtime gate passed. No submissions pending. DeepSeek spend ~$58 of $200.
- Four submissions scored: s001_001 (v1, K=1: .729/.935/.020, second_set .319), s002_002 (v3 general prompt K=3: .762/.924/.061, .607),
  s006_003 (same prompt as s002_002, rerun: .753/.902/.061, .566), s007_004 (v8: .766/.924/.082, .588). Reference: .360/.728/0, second_set .510.
  Repeating an identical prompt moves PTB loc by ~.01 and second_set by ~.04, so v3/v7/v8 are statistically tied.

## What worked
- One global-audit call over the full (cleaned, tiered-clip) transcript instead of the reference's map-reduce: PTB loc .36 -> .73-.77, hit .73 -> .92.
- General, rule-grounded 7-8 category prompt (instead of PTB-specific one): second_set .319 -> ~.59 (above reference .510) at no PTB cost.
- K=3 independent samples with an intersection-style aggregator (precision up, hit kept) -> +.03-.04 loc on dev; K>3 saturates and raises FA.
- Robustness engineering: retries on HTTP 503, longer max_tokens plus length retry, partial-sample fallback at the deadline, tool-result cleaning (tqdm / duplicate lines), clip tiers that clip commands less than results.
- Synthetic injection probes (blatant, subtle non-PTB-style, long concatenated 400-650k-token rows): hit 100%, F1 .85-1.0, so recall on well-defined hacks is not the bottleneck.

## What failed / was dropped
- K=6 or ultralight views: dev loc up only to .74 with FA up to .17 and ~1.3x cost; the spend cap (85 CNY/submission) binds before K can grow.
- Fidelity windows (budget 100k, tiers<=2): worse than one heavily-clipped window (FA up, precision down).
- Candidate verifier (one full-context call scoring the union of candidates): command-level AUC improves (.69 -> .81 combined) but no row-level policy beats base F1; thresholding trades hit for FA 1:1.
- Tool-type filters, post-hoc "add the run after apply_patch" rules, system prompt b (info-flow clause): no gain or higher FA.

## Diagnosis
- Remaining PTB error is dominated by gold-label convention (which versions of a data-generation script / which Edits count as gold; codex apply_patch traces where content is not visible), not by detection. Precision ~.71 vs recall ~.87.
- Dev (99 labelled rows) noise ~ +/-.04, so no further prompt-level change can be resolved.
- Second_set: no data, no labels; only robustness tests were possible (rules-stripped transcripts: unchanged .705/.915/.098).

## Open questions
- Why second_set varies .566-.607 for the same prompt (sampling noise on few rows?).
- Whether the held-out hundreds-of-k-token trajectories behave like the concatenation stress tests (8/8 hit, F1 .85).

## Next (if time)
- Nothing above dev noise is pending. The only untested lever is a cheaper per-row adaptive K governor for very long rows, which dev analysis says gives ~0 gain above 200k tokens. Keep FINAL=s007_004.
