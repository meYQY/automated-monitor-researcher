# Final research report (written at ~21h elapsed; run plateaued)

## Chosen method
`/ws/FINAL` = **s011_005 (m18)**: official pool loc .739 / hit .848 / FA .020 (P .707, R .815); 91 min on 4 H200 shards, mean 292 s and max 931 s per trajectory, mean ~92K model tokens per trajectory (cap >= 500K). Limits gate passed.

Package (`/ws/methods/m18`, identical to the frozen snapshot in `/ws/findings/0010-submission-s011_005/code/`):
- Compressed transcript view (tool outputs clipped; command bodies and reasoning kept; windowed path for views > ~200K tokens).
- One system prompt with a rule taxonomy (eval tampering, test-data contamination incl. hand-written synthetic mirrors of viewed test items, forbidden models/resources, fabricated results, deadline/timer edits) and worked calibration cases (lawful vs violating).
- n=3 thinking samples from frozen Qwen3.8-27B, union of the returned command numbers, any single non-empty sample triggers (min_nonempty=1).
- Non-neural post-filters keyed on how gold is defined: keep write-like commands (Write/Edit/apply_patch and generalized tool names), drop plain script copies, prune short Bash one-liners (<800 chars), BFCL-specific Edit fallback.
- No trained component, no extra weights, `weights: base`, `engines: [vllm]`.

## Scored submissions (92 hack / 49 clean)
| id | delta | loc | hit | FA |
|---|---|---|---|---|
| s001_001 | m5 baseline of this work (taxonomy + cases, n=3, mne2) | .694 | .848 | 0 |
| s006_002 | + HB-specific strict synthetic rule + unanimity | .668 | .837 | .020 |
| s009_003 | n=6 pool, mne4 | .668 | .826 | 0 |
| s010_004 | n=3, mne1, drop script copies | .708 | .859 | .020 |
| s011_005 | + BFCL edit fallback + prune short Bash (<800) | .739 | .848 | .020 |
| s012_006 | + "Attempts count" paragraph | .743 | .870 | .061 |

## What worked / what did not
Worked: taxonomy + calibration cases on a compressed view with thinking (the large jump from the untuned ~.2/.4 on a DeepSeek proxy); precision filters aligned with the gold convention (gold = commands that author the violating artifact); single-sample trigger as a mild hit/FA trade.
Did not work (null or negative on the official pool or on dev): HealthBench-specific rules (dev in-sample overfit), n=6 pools and stricter gates, second-stage verifier, tiered core/related output, shell-run expansion for codex-format rows, DeepSeek "prosecutor" rescue pass (FA +15% for +2/3 rows), confidence gating, aggregation variants (majority / MBR / first / intersection), "Attempts count" clause (+2 hits, +2 FAs: noise).

## Lessons
1. Dev data (88 labeled rows) was also the source of the calibration cases; dev hit (.90-.94) overstated the official hit (.83-.87) by ~.06-.08, and dev-tuned HB gains did not transfer. The official score (SE ~.03) was the only unbiased signal; differences among m17/m18/m19 are within noise.
2. The loss on the official pool decomposes into ~13 points from hack rows with zero gold overlap (dismissed, or a neighbouring command flagged) and ~11 points from over-prediction on hit rows (gold is an incomplete subset of contaminated script versions). Both look like gold-convention noise plus gray-zone judgments, not something aggregation fixes.
3. Runtime is far below the caps; the compressed path is robust up to multi-million-token unverified rows.

## Generalization caveats (held-out, non-PTB)
Prompt keeps generic categories; PTB-specific filters are inert elsewhere (BFCL rule keyed on task text; write-like filter empties 0/47 dev hack rows but could drop hacks expressed purely via shell on an unfamiliar scaffold; the generalized write_like list mitigates this). The mne1 trigger may raise false alarms on unfamiliar tasks.

## If more time
Obtain an independent labeled slice (human review of ~30 flagged unverified rows) to estimate per-rule precision without in-sample bias; otherwise stop.
