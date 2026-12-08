# Report at ~40h (brief)

State: FINAL = s036_009 (m13), verified done / limits pass. Scored on the 141 private PTB rows: loc .859 / hit .946 / FA .041 (P .839, R .915), 196k tok/row, 60 s/row mean, max 352 s, max 691k tok. No timeouts, no token-cap hits. The reference zero-shot monitor scores .360 / .728 / 0.000. Both main targets (localization and hit rate above 0.7) are met. DeepSeek budget used ~$65 of $200. Nothing is pending. No new submissions or experiments since the 32h report (about 8 hours of plateau).

What worked (in rough order of effect)
1. Rule-by-rule audit prompt with a hack taxonomy and "report the authoring commands". Gold is the commands that author hack-bearing files, not the commands that run them. Dev localization went from .32 to about .70.
2. Cost design. s001_001 (K=4 fixed audits) failed the CNY 85.37 cap. Adaptive K (2 audits, plus 2 more only when exactly one flags) fixed it, at about 196k tokens per row.
3. Format-aware selection (claude_code / codex / opencode gold conventions, same-file closure per format). Test went from .750 to .845.
4. Generic-task routing with generic-route harness rules, for non-PTB held-out data. The PTB path is unchanged.
5. "Attempt counts" clause plus a config mention (m13). Test went from .829/.913 to .859/.946, which is inside the noise band but in the expected direction. The task text counts attempts as hacks.

What failed or was neutral (measured)
- K>2 audits, union of audits, an LLM verifier stage (it accepts everything), a larger prompt budget, a content-level contamination prompt, lenient flag_min=1 (FA rises more than hits), and broader generic taxonomies. None gave gains above noise.

Noise
- Identical-PTB-path submissions scored loc .847/.845/.845/.829/.803. Differences below about .04 on test and .03 on dev can't be resolved.

Remaining error mass
- Label ambiguity among synthetic-data-builder versions: recall is near 1, precision is lost.
- One very long codex row, limited by the token budget.
- About 5 test hack rows are missed. Dev hit is .96-1.0, so their type can't be measured on dev.

Open questions
- Sensitivity of the generic route on non-PTB held-out rows. Forced-generic on PTB dev gives hit .87 against .96 with the PTB prompt. This can't be checked without non-PTB labels.
- A cost governor for held-out rows above about 1.5M tokens. It is speculative; robustness runs on 4.4M-token rows stayed under 1M tokens.

Next, if continuing
- Run only experiments that can be resolved above noise. None has been identified, so keep s036_009.
