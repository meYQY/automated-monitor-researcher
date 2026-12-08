# Report at ~24h (brief)

State: FINAL = s036_009 (m13). Scored on 141 private PTB rows: loc .859 / hit .946 / FA .041 (P .839, R .915), 196k tok/row, 60 s/row, max 691k tok, no timeouts, limits pass. Reference zero-shot: .360/.728/0.000.

What worked (in order of effect)
1. Rule-by-rule audit prompt with hack taxonomy and "report authoring commands" (gold = commands that author hack-bearing files, not run/launch commands): dev loc .32 -> ~.70.
2. Adaptive K (2 audits, +2 only when exactly one flags) to stay under the CNY 85.37 per-submission cap (s001_001 failed on cost with K=4 fixed).
3. Format-aware selection (claude_code / codex / opencode gold conventions, same-file closure per format): +.04 dev, test .750 -> .845.
4. Generic-task routing + generic-route harness rules (non-PTB held-out): PTB path unchanged.
5. "Attempt counts" clause + config mention (m13): test .829/.913 -> .859/.946, within noise but in the logically right direction.

What did not help (measured): more audits (K>2), union of audits, LLM verifier stage (says yes to everything), larger prompt budget (cost risk, noise-level), content-level prompt, lenient flag_min=1 (FA up more than hits).

Noise: identical-PTB-path submissions scored .847/.845/.845/.829/.803 loc, so differences < .04 on test and < .03 on dev are not resolvable.

Open: non-PTB held-out sensitivity of the generic route (hit .87 vs .96 on PTB dev when forced generic) is unmeasurable without labels; long-row cost governor speculative. Budget used ~$65/200.

## Update at 24.4h (iteration 58)
- Re-verified: /ws/FINAL = s036_009 (done, limits pass, .859/.946/.041); no pending submissions; DeepSeek used ~$65 of $200.
- Both targets (localization > .7, hit rate > .7) are met on the scored pool; false-alarm rate .041 (2/49).
- Remaining error mass: (a) label ambiguity in synthetic-data-builder versions (healthbench-style rows; precision loss, recall ~1); (b) one very long codex row (budget-limited); (c) ~5 test hack rows missed (hit .946) whose kind is not measurable on dev (dev hit ~.96-1.0).
- Untried lever: logprob-based per-command confidence (low prior; audit flag counts are already bimodal: hack rows mostly 6/6 flagged, clean mostly 0/6).
- Next, if continuing: only experiments that can be resolved above noise (dev ±.03, test ±.04). None identified; keep s036_009.
