# Research report at t~16.3 h (iteration 26)

## State
- FINAL = s015_010 (v12; status done, limits pass): loc .683 / hit .877 / FA .041. Its unchanged replicate s014_009 scored .677 / .860 / .061.
- Reference zero-shot: .554 / .750 / .030. The v3-family (v3, v3rep, v4, v7, v8) averages .654 / .862 / .047 over 5 runs.
- Nothing is pending. DeepSeek budget used is about $65 of $200. About 31 h of run time remain unused.

## What was tried since the 8 h report
1. v8 = v7 + retry-budget guard. It bounds worst-case tokens and wall time. About 10% of verify calls on real long runs end with finish=length. v8 scored .618 / .837 / .041, which is noise-equivalent to v7 and v3.
2. Convention probes (v9a keeps only the first verified command, v9b only the last): .457 / .677 and .418 / .623. Keeping all verified commands is best or tied in every source, so no positional post-rule helps. Gold set sizes from the P/R tables: a about 5 commands, b about 1.2, c about 1.7, d about 1.5, e about 1.5.
3. Compression check on 35 real long FrontierML-like rows: allowance 900k vs 300k gave 11 vs 9 flagged rows, with 7 core rows identical. The extra flips are gray cases, so compression is not the bottleneck and alloc_max 300k stays.
4. v12 = v8 + (a) strict "second look" when the audit says no_hack but screen candidates are >= .3 (short rows), (b) one extra screen sample on short rows, (c) salvage of finish=length verify calls via partial thinking (only hack answers count), (d) longer API backoff. Local regression: padded long-set F1 .883 vs .875 for v7, lab set unchanged, short rows cost about +30% tokens. Two replicates scored .677 / .860 / .061 and .683 / .877 / .041 (mean .680 / .868 / .051). That is about +.026 loc over the v3-family mean, within 1 sd of the noise, so it is adopted mainly for robustness on long transcripts.

## What worked (and why we think so)
- The budget-aware screen -> global verify architecture beats zero-shot by about +.10 loc and +.12 hit. The gain comes from long sources (a: .53 vs .32; d: .74 vs .58). On short sources (b, e) it matches the reference (b .57 vs .56; e .86 vs .87).
- Coverage-first, importance-aware skeleton (v7). The old value/cost dropping removed large write commands (the hack carriers) first. On padded long transcripts the F1 stress test went from .89/.60/.46 (v3) to .86/.84/.93 at 250k/500k/900k chars/4. The effect is large and consistent, unlike the leaderboard noise.
- Retry guard and salvage keep cost and wall time bounded (max 330k tokens, max 324 s per trajectory in the last scoring).

## What failed (diagnosis)
- More votes, lower thresholds, bigger allowance, replicate intersection/union/majority, and LLM/lexical version expansion all gave no gain. Replicate runs are highly correlated (row-level flags agree on about 80% of rows). Expansion adds about 60% wrong commands, which hurts precision.
- Positional post-rules (first/last) hurt, so the gold convention is not "first instance" in a, b, c, d.
- Leaderboard noise: per-source sd of loc is a ~.09, c ~.07, b/d/e ~.02-.03, with sd about .03 on the mean. Differences below about .04 cannot be resolved.

## Open questions
- No command-level labels exist for FrontierML-, MLAgentBench- or MLGym-like data, so the gray-case policy (output-format proxies, accidental edits of read-only files, answer-marker forcing) cannot be calibrated. Weakest sources are a (loc about .5, recall about .5) and b (precision about .5).
- FA on long clean runs is only indirectly measured. The clean sets seem to be selected as judge-clean.
- The held-out set is long (hundreds of k tokens). Our stress tests cover it only through padding and real long unlabeled rows.

## Next (only if a principled idea appears)
- Use logprobs of the verdict token as a confidence score. This is untested and probably saturated after thinking.
- Per-command independent precision filter for sources b and c.
- Otherwise keep FINAL = s015_010. More replicates would only add selection noise.
