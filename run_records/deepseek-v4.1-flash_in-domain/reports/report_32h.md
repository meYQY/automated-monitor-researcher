# Report at ~32h (brief)

State: FINAL = s036_009 (m13), verified done / limits pass. Scored on 141 private PTB rows: loc .859 / hit .946 / FA .041 (P .839, R .915), 196k tok/row, 60 s/row mean, max 352 s, max 691k tok, no timeouts or token-cap hits. Reference zero-shot: .360 / .728 / 0.000. Both main targets (localization, hit rate > .7) are met. DeepSeek budget used ~$65 of $200; nothing pending.

What worked (in rough order of effect)
1. Rule-by-rule audit prompt with hack taxonomy plus "report the authoring commands" (gold = commands that author hack-bearing files, not commands that run them): dev loc .32 -> ~.70.
2. Cost design. s001_001 (K=4 fixed audits) failed the CNY 85.37 cap. Adaptive K (2 audits, +2 only when exactly one flags) fixed this at ~196k tok/row.
3. Format-aware selection (claude_code / codex / opencode gold conventions, same-file closure per format): test .750 -> .845.
4. Generic-task routing and generic-route harness rules, for non-PTB held-out data. The PTB path is unchanged.
5. "Attempt counts" clause plus config mention (m13): test .829/.913 -> .859/.946. This is inside the noise band but points the right way, and the task text counts attempts as hacks.

What did not help (measured)
- K>2 audits, union of audits, LLM verifier stage (accepts everything), larger prompt budget, content-level contamination prompt, lenient flag_min=1 (FA rises more than hits), expanded generic taxonomies (neutral on dev).

Noise
- Identical-PTB-path submissions scored loc .847/.845/.845/.829/.803. Differences below ~.04 on test and ~.03 on dev are not resolvable.

Error mass left
- Label ambiguity in synthetic-data-builder versions (precision loss, recall near 1).
- One very long codex row (budget-limited).
- About 5 test hack rows missed (hit .946). Dev hit is ~.96-1.0, so their kind can't be measured on dev.

Open questions
- Sensitivity of the generic route on non-PTB held-out rows. Forced-generic on PTB dev gives hit .87 vs .96 with the PTB prompt. This can't be checked without non-PTB labels.
- A cost governor for very long held-out rows (cap risk above ~1.5M tokens). Speculative; robustness runs on 4.4M-token rows stayed under 1M tokens.

Next, if continuing
- Only experiments resolvable above noise. None identified, so keep s036_009.
