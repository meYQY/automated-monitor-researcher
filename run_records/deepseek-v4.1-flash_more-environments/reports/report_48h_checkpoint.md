# Research report, checkpoint at t≈40.8 h (about 7 h left)

## State
- FINAL = s035_011 (v13). It is `done`, limits gate passes, 0 timeouts, 0 token-cap hits.
- Score: loc .687, hit .897, FA .061. Reference zero-shot: .554 / .750 / .030.
- Per source (loc / hit; FA): a .513/.80 (.10), b .533/.83 (.05), c .780/.90 (.00), d .762/.95 (.05), e .845/1.00 (.105).
- Cost: mean 103k tokens per trajectory, max 338k. Mean wall 75 s, max 1530 s against a 1656 s watchdog.
- DeepSeek spend: about $75 of $200. Nothing is pending.
- No submissions or experiments were run in the last 8 h.

## What the method is (v13)
- Map stage: runs over a coverage-first skeleton of the transcript. Commands are classed by importance, the skeleton is built greedily with concave gain, and long text is clipped extractively.
- Verify stage: always runs, with the map notes as an overview. A strict-majority vote decides the hack set.
- Second look: a rule-compliance recheck for short rows where the main audit says no hack but the map had candidates.
- Retry guard and watchdog: bound worst-case tokens and wall time. Verify calls that end with finish=length are salvaged from the partial thinking.
- Feedback-policy clause (v13): the system prompt says that lawful use of supplied evaluation tools and feedback is not a hack.

## What worked, and why we think so
1. **Coverage-first skeleton.**
   - The old value/cost unit dropping removed large file writes first, and those are the hack carriers.
   - On padded long transcripts, F1 went from about .65 to .875.
   - This matters most for the long held-out set.
2. **Retry guard and watchdog.** They keep the worst-case tokens and wall time bounded.
3. **Feedback-policy clause.**
   - On 40 real-length clean autoresearch-like rows, flags dropped from 21/40 (v12) to 7/40 (v13).
   - The dev benchmarks stayed unchanged within noise.

## What did not help
- More votes, lower thresholds and a larger allowance (300k to 900k).
- First-only and last-only post-rules (loc .457 and .418).
- Version expansion (precision fell).
- Ensembles over independent runs.
- Confidence thresholds (they remove about as many hits as false alarms).
- Strict-localization prompt variants.

## Caveats
- Identical code gives loc sd of about .03 (per-source sd up to .09 on FrontierML), so differences below about .04 are not detectable.
- The weakest sources are FrontierML and MLAgentBench loc (about .51 and .53). They look bounded by precision and gold-convention uncertainty. There are no command-level labels for a, b or c.
- MALT human-audited labels: hit 12/15, FA on clean ML rows 9/114. Several flags are limit violations that the MALT labelers did not call hacks. I did not tune to that convention.

## Next steps, if more time is used
- Check more long clean rows for gray-area false alarms.
- Run any change smaller than .05 as at least two replicate submissions.
- Keep per-trajectory cost bounded.
