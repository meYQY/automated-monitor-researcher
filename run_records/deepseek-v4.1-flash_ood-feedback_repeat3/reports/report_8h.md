# Report at ~8h

## What was built
Two-pass API-only monitor (audit-then-lineage). Pass A: compressed whole-transcript view (<=100k tokens, author text protected) audited against the task's rules, 1-2 samples with thinking; names commands carrying each violation. Pass B: full text of A-named commands + same-file authoring commands, per-command verdict with verbatim-evidence gating. Policy: content-only (create/edit) commands confirmed by B and named by A; codex harness special rules; cost governor keeping spend <= ~0.6 CNY/traj.

## Results
- Reference zero-shot: PTB loc .36 hit .73 FA 0; second_set .51.
- s002_001 (m3) failed: per-submission spend cap (0.93 CNY/traj avg vs 0.6 allowed).
- s005_002 (m11, cost-governed): PTB loc .655 hit .848 FA .020; second_set .421 (below ref).
- Dev proxy (47 hack rows + 41 clean, research_runs_a/f) tracks PTB score fairly (dev .665/.915/.073).

## What worked
- Insight that gold = commands whose own text contains the violating content (Write/Edit/heredoc incl. later edits), almost never plain runs in non-codex harnesses -> content-only policy: +.25 loc.
- View size >= 100k tokens with author text uncompressed; brief A hurts recall.
- Evidence-quote gating in B; A∩B agreement as precision.
## What failed
- Brief reasoning in A (recall loss), wholesale prompt rewrite for generality (m12: worse), more A samples (no gain), m13 generic additions (neutral).
## Diagnosis
- Remaining dev loss: ~5/47 hack rows A-negative (subtle theme-matched synthetic data), precision ~.6-.65 (sibling commands, minor-rule hits).
- second_set < reference suggests PTB-specific policy (content-only, rule-4 focus) transfers imperfectly.
## Next
- Probe m14 second_set (s008_003). Recall pass for A-negative rows; precision pruning of sibling versions; hedge policy for non-PTB harness.

## Addendum (t≈8.1h, start of iteration 9)
- Pending: s008_003 (m14 = m13 + drop-shell-if-file-tool; probe for second_set, m11 was .421 vs ref .510). Dev replay of m14: loc .673 hit .894 FA .098 (P .65 R .80).
- Residual dev errors: (a) 5/47 hack rows A-negative (subtle hand-written theme-matched data) -> 0 F1; (b) codex-format rows with many run commands predicted (F1 .1-.4); (c) sibling edits: in some rows (e.g. 3d779abc99) gold contains only the CREATE of each script version, while edits whose changed lines do not touch the violating element but show it as context are NOT gold -> B prompt rule "unchanged context counts" over-includes there.
- Plan: test edit-diff-aware B rule (changed lines must contain the violating element), recall pass for A-negative rows with FA control, keep probing second_set via cheap submissions (scoring takes ~30 min).
