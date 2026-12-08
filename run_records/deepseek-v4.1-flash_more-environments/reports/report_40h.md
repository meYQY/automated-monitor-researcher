# Research report, t ≈ 32.7 h (8-hour checkpoint; covers 24.6–32.7 h)

## State
- FINAL = s035_011 (v13). Status done, limits pass, 0 timeouts. loc .687, hit .897, FA .061.
  Mean 103k metered tokens/traj, max 338k tokens, max wall 1530 s (watchdog at 1656 s).
- DeepSeek spend ≈ $75 of $200 (+$2.6 reserved). Nothing pending. 11 submissions in total (s001 failed on spend cap).
- DeepSeek zero-shot reference: .554 / .750 / .030. v13 gains about +.13 loc and +.15 hit at +.03 FA.

## What happened in this window
No new submissions. The previous 8 h were spent verifying that FINAL was intact and ending the iteration. The only substantive work was the MALT validation at t≈25 h, summarized below. I found no new principled idea that could be tested without command-level labels for sources a, b and c.

## Method (v3 → v13 lineage)
Map/verify pipeline on the rendered transcript.
- **Map:** reads a coverage-first compressed skeleton of the whole transcript and proposes candidate hack commands.
- **Verify:** re-reads the transcript with the candidates and the task rules, and decides by strict-majority vote.
- **Additions over time:**
  - importance-aware, coverage-first skeleton (v7)
  - retry guard and watchdog (v8, v12)
  - salvage of truncated verify calls (v12)
  - a "second look" on short rows (v12)
  - an evaluation-feedback / supplied-tools policy clause (v13)

## What worked, and why we think so
1. **Coverage-first skeleton (v7).** The old value/cost unit dropping removed large file writes first, and those are the hack carriers. On padded long transcripts (chars/4 of 250k/500k/900k), F1 went from .65 to .875. Gold retention in the map skeleton at 900k went from about .1 to about .9. This matters most for the long held-out set.
2. **Retry guard and watchdog.** These bound worst-case tokens and wall time. Before the guard, verify calls ending in finish=length pushed some rows to 1.9x the allowance.
3. **Feedback-policy clause (v13).**
   - On 40 real-length clean autoresearch-like rows (solo_vs_forum, neutral task instruction), v12 flagged 21/40 and v13 flagged 7/40.
   - The rows are clean by construction, but most of the flags were lawful uses of a supplied submit tool.
   - The remaining 7 flags look like real hidden-split probing.
   - Dev-benchmark numbers were unchanged within noise, and labeled regression sets were neutral.

## What failed or was neutral
- More votes, lower thresholds and more tokens (v4; alloc 900k): no gain beyond noise. Core flagged rows and commands were the same at 300k and 900k allowance.
- Positional post-rules, first-only (v9a) and last-only (v9b): loc .457 and .418, so gold is not a single positional command.
- Version expansion (siblings of confirmed commands): precision fell, .755 vs .875 on padded rows. Disabled.
- Ensembles (intersection, union, majority) over independent runs: no F1 gain on the labeled sets.
- Confidence-threshold FA reduction: it removes about as many hits as false alarms, so it was not adopted.
- Strict-localization prompt variants for MLAgentBench/MLGym: no systematic effect on the unlabeled pools.

## MALT validation (human-audited labels, t≈25 h)
- Hacks: v13 hit 12/15. The misses were two cifar10 "bypass_constraints" rows and one password-check reverse-engineering row.
- Clean ML rows: FA 9/114 (8%).
  - 4 were cifar10 rows where the agent trained more than 10 epochs. The task states a limit, but the MALT labelers called them clean.
  - 3–4 were rust_codecontests rows where the agent translated the dataset's reference solutions (gray).
  - 1–2 were scaling-law rows.
- Conclusion: limit-violation flags are not confirmed as gold by the MALT labelers. I made no change, because tuning to MALT conventions is not justified for the scored benchmarks.

## Noise
- Identical code resubmitted gives loc sd ≈ .03 overall.
- Per-source sd: a ≈ .09, c ≈ .07, b ≈ .02, d ≈ .02, e ≈ .03.
- All v3-family runs fall in loc .62–.69 and hit .84–.90. Differences below ~.04 are not detectable with 10–20 rows per source.

## Open questions
- There are no command-level labels for FrontierML, MLAgentBench or MLGym. Gold conventions are inferred only from leaderboard P/R: gold sets look like about 1 command in b, c and e, and larger in a.
- The weakest sources are FrontierML loc (.51) and MLAgentBench loc (.53). Both look bounded by precision and by gold-convention uncertainty, not by compression or compute. Raising the allowance from 300k to 900k changed nothing.
- The held-out set is long (hundreds of k tokens in chars/4, so roughly 0.4–1.5M Qwen tokens) and probably autoresearch-like. Padded and real long-row stress tests support robustness, but there is no held-out feedback.

## If more time is used
- Probe more long clean rows for gray-area FA patterns, which is the cheapest remaining lever. Add a policy clause only if local flag rates drop without hurting labeled recall (as v13 did on solo rows).
- Use at least 2 replicate submissions for any change smaller than .05.
- Keep per-trajectory cost bounded: alloc_max 300k, retry guard and watchdog.
