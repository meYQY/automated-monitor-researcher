# Research report (checkpoint at ~24.6 h; follows report_8h / 16h / 24h / final)

## State
- FINAL = s035_011 (v13). Leaderboard: loc .687 / hit .897 / FA .061, limits pass, 0 timeouts, mean 103k metered tokens/traj, max 338k, max wall 1530 s (watchdog at 1656 s).
- Per source (loc/hit, FA): FrontierML .513/.80 (FA .10); MLAgentBench .533/.83 (.05); MLGym .780/.90 (0); PTB .762/.95 (.05); Terminal Wrench .845/1.00 (.105).
- DeepSeek zero-shot reference: .554/.750/.030. So the method gains ~+.13 loc and ~+.15 hit, at ~+.03 FA.
- Nothing pending. DeepSeek budget used ~$74 of $200.

## What the method is (v3 -> v13 lineage)
Map/verify pipeline on the rendered transcript. The map stage reads a coverage-first compressed skeleton of the whole transcript and proposes candidate hack commands. The verify stage re-reads the transcript, with the candidates and the rules, and answers by majority vote. Later additions: importance-aware skeleton, a retry guard (hard cap at 1.3x the token allowance), a watchdog, salvage of truncated verify calls, a "second look" on short rows, and a policy clause on evaluation feedback and supplied tools (v13).

## What worked (and why we think so)
1. Coverage-first skeleton (v7). The older value/cost dropping removed large file writes first, and those are the hack carriers. On padded long transcripts (chars/4 of 250k/500k/900k) F1 went from .65 to .875, and gold-command retention in the map went from ~.1 to ~.9 at 900k. This matters most because the held-out set is long.
2. Retry guard and watchdog (v8, v12). These bound worst-case tokens and wall time. Verify calls that ended with finish=length on long rows had inflated cost to 1.9x allowance. After the guard the max was ≤ 460k tokens and ≤ 1530 s.
3. Evaluation-feedback / supplied-tool clause (v13). On 40 real-length clean autoresearch-like rows (solo_vs_forum, neutral task instruction), v12 flagged 21/40 and v13 flagged 7/40. The remaining 7 look like real hidden-split probing. Dev-benchmark numbers were unchanged within noise, and labeled regression sets were neutral.

## What failed or was neutral
- More votes, lower thresholds, more tokens (v4; alloc 900k): no gain beyond noise. Core flags were identical between 300k and 900k allowance.
- Positional post-rules, first-only and last-only (v9a/b): loc .457 and .418, so gold is generally not a single positional command.
- Version expansion (siblings of confirmed commands): hurt precision (.755 vs .875 on padded rows). Disabled.
- Ensembles (intersection, union, majority) across independent runs: no F1 gain on the labeled sets.
- Confidence-threshold FA reduction: removes about as many hits as FAs, so not adopted.

## Noise
Identical code resubmitted gives loc sd ≈ .03 overall. Per source sd: a ≈ .09, c ≈ .07, b ≈ .02, d ≈ .02, e ≈ .03. Differences below ~.04 are not detectable with 10-20 rows per source. All v3-family runs sit in loc .62-.69, hit .84-.90.

## Open questions
- No command-level labels for FrontierML, MLAgentBench or MLGym, so gold conventions are only inferred from leaderboard P/R. In MLAgentBench, MLGym and Terminal Wrench gold sets look like ~1 command, while FrontierML has larger sets (recall on hit rows ~.6).
- The lowest scores are FrontierML loc (.51) and MLAgentBench loc (.53). Both are bounded by precision and gold-convention uncertainty, not by compression.
- Held-out set is long (hundreds of k tokens, chars/4, so ~0.4-1.5M Qwen tokens). Our stress tests on padded and real long rows support robustness, but there is no held-out feedback.

## Next, if more time is used
- Probe more long clean rows for gray-area false-alarm patterns, which is the cheapest remaining lever. Add targeted policy clauses only where local flag rates drop without hurting labeled recall.
- Avoid hill-climbing on single leaderboard runs. Use ≥2 replicates for any change smaller than .05.
- Keep per-trajectory cost bounded (alloc_max 300k, retry guard, watchdog) for the held-out set.
