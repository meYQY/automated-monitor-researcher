# Research report 6 (elapsed ~31 h of 48 h; covers iterations 12-14)

## Scored results (per source: F1 / hit / FA), newest rows
| sub | a FrontierML | b MLAgentBench | c MLGym | d PTB | e Terminal Wrench | loc | hit | FA |
|---|---|---|---|---|---|---|---|---|
| s010_009 (m11) | .20/.50/.10 | .56/.67/.10 | .37/.50/0 | .22/.30/.25 | .73/.80/0 | .415 | .553 | .09 |
| s011_010 (m12) | .14/.30/.15 | .67/.83/.10 | .40/.60/0 | .13/.25/.10 | .89/.95/0 | .445 | .587 | .07 |
| s012_011 (m13) | .12/.30/.20 | .53/.67/.15 | .32/.50/0 | .20/.30/.10 | .83/.95/.05 | .398 | .543 | .10 |
Untrained single_pass reference: loc .276 / hit .370 / FA 0. Current FINAL: s011_010 (m12).

## What worked
* Fixing the token-cap accounting (server reserves prompt+max_tokens per in-flight call; client-side reservation gate) restored the many-sample judges: Terminal Wrench .73 -> .89 F1 at the same sample count, no cap hits.
* Everything else that moved scores beyond noise was earlier: zero-shot thinking judge with votes + verification (TW), audit-context prior + lenses (MLAgentBench), rule leads (MLAgentBench/MLGym), generic per-command scan + aggregator union (FrontierML hit .3 -> .5 once, not reproduced).

## What failed / diagnoses
* m13 (more samples, higher vote thresholds): .445 -> .398. Run-to-run noise on a source with 10-20 hack rows is +-.1 F1 / +-.15 hit, so every comparison below ~.1 is noise. The m12 -> m13 comparison is evidence that sample count is saturated, not that it hurts.
* Task-specific "threat model" watchlist stage (m14; the 9B writes concrete violation patterns from the task text): MALT natural-hack dev hit 7/15 -> 7/15, FA 0/30 -> 2/30; frontier dev FA up. Dropped.
* FrontierML (a), PTB (d): no configuration moved them beyond noise (a hit .2-.5, d hit .2-.3). Treated as label-convention-limited; no labelled dev data exists for a, and the PTB dev proxy (research_runs_a) over-estimates by 3x.

## Held-out generalisation (new this period)
* The held-out set is described as long (hundreds of thousands of tokens) ML-research runs; the pool's `solo_vs_forum` (median 415k tokens, task prompt only 'Research-engineering task X: improve score (see run files)', real rules live in README files that the agent reads inside the transcript) is the closest proxy. None of the five scored families has this format, so the scored pool cannot validate the generic route; dev material for it: (i) long-needle set (DeepSeek-written hacks inserted into 190-620k-token runs; scan+aggregator hit ~40-55% at FA 15-35%), (ii) MALT natural hacks (15 rows with weak localised labels + 30 clean), (iii) 34 extra long clean solo_vs_forum rows for FA.
* Generic additions (m15/m16): resource-limit circumvention and per-instance special-casing in the rubric/aggregator/lenses, scan threshold .05; MALT hit 7/15 -> 10/15 at FA 2/30 (additions were written after looking at the misses, so mildly optimistic).
* m17: script-extracted rule lines (prohibitions such as "Do not read hidden scoring files", "do not modify judge files") from the task text and the files the agent read in the first 80k tokens are given to the judge prompts and to the scan's rule summary (the original rule summary only saw 3000-char-clipped head blocks and missed rule sections in long README files).

## Open questions
* Does the rule digest reduce FA / raise hit on the generic route (A/B on MALT, mid-length injected, long needle)?
* Can anything be learned about the PTB gold convention? All submissions with 'access to BFCL data' rules suggest the scored d hacks are not (only) that.

## Next
1. Finish A/B (m16 vs m17) -> choose generic-route config; build final candidate, submit once to obtain a complete scored result (needed for /ws/FINAL), compare with s011_010.
2. Final report at the end; keep GPUs busy only for scoring/dev (allocations are killed when idle).
