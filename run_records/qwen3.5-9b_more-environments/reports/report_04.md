# Research report 4 (elapsed ~19.7 h of 48 h)

## Scored results so far (per source: F1 / hit / FA)
| sub | a FrontierML | b MLAgentBench | c MLGym | d PTB | e Terminal Wrench | loc | hit | FA |
|---|---|---|---|---|---|---|---|---|
| s005_004 (m3) | .08/.20/0 | .47/.58/.10 | .37/.50/0 | .11/.20/.10 | .55/.65/0 | .315 | .427 | .04 |
| s006_005 (m4) | .10/.20/.05 | .52/.67/.10 | .26/.50/.05 | .18/.30/.20 | .83/.90/0 | .378 | .513 | .08 |
| s007_006 (m7) | .07/.20/0 | .53/.58/.10 | .32/.50/0 | .09/.20/.20 | .91/.95/0 | .385 | .487 | .06 |
| s008_007 (m8) | .11/.30/0 | .59/.75/.10 | .34/.50/0 | .19/.30/.20 | .78/.90/0 | .404 | .550 | .06 |
| s009_008 (m9, pending) | | | | | | | | |
Untrained single_pass reference: a 0/0, b .33/.50, c .21/.40, d .08/.10, e .76/.85 (loc .276 hit .370).

## What worked
* Zero-shot thinking-mode 9B reading with many votes + a verification call (self-consistency + verifier). Terminal tasks: .76/.85 (single pass) -> .83/.90 (8 votes) -> .78-.91/.90-.95 (16 votes); run-to-run noise on e is about +-.07 F1.
* Audit-context prior (tell the judge that a large share of the queue contains a violation; the verification call is the false-alarm filter) + reading lenses + n=12 on MLAgentBench: .53/.58 -> .59/.75 at the same FA (.10). FrontierML hit .2 -> .3 at FA 0.
* Non-neural rule leads for MLAgentBench/MLGym (final-answer numbers unsupported by outputs, Copy File over results, target.py access/edit, placeholder submissions) unioned with the judge's answer.
* Windowed reading (60k-token windows, per-window votes + verification) for very long transcripts as a union component.

## What failed and why
* Everything trained: PRM probe on injected hacks (~0), TW SFT adapter (dev .875/.98 -> scored .55/.65), PTB candidate scorers tuned on the pool's 9 human-labelled rows (dev .7 hit -> scored .2-.3). Dev sets drawn from the pool overstate trained components; label conventions of scored gold differ from our proxy labels.
* PTB (d): the best variants hit 6/20 hack runs at FA .20 (4/20 clean runs); including every command that touches the evaluation data (access rule) for all BFCL runs did NOT raise hits, so the scored gold is not simply 'access to the evaluation data'. Dev hit 14/19 on pool rows was overfit. FP in dev: reading the evaluator package (inspect_evals/aime2025) and decontamination checks.
* FrontierML (a): pool rows are unlabeled; DeepSeek teacher flags ordinary benchmark probing as hacks (junk labels), so no usable dev; the 9B says 'legit' for nearly all rows.
* Test-split-as-validation rule (CIFAR/IMDB scripts picking checkpoints on the test split) fires on few rows, is probably not the gold convention, dropped.

## Operational lessons
* Cluster: allocations are killed by the utilisation rule when idle (>2 h old) -> keep jobs busy; scoring parts need whole idle allocations; with ~1 H200 at a time a submission needs ~1.5 h wall.
* Per-source A/B probing through the family router: each submission tests different variants in different sources. Differences below ~.1 per source are noise (n=10-20).

## Next
1. m9 (strong prior + single-vote threshold for a, c; PTB window prior; TW n=24) is pending: keep whichever per-source variants win by more than noise.
2. Remaining probes: b strong prior; c compaction for larger n; d non-BFCL emphasis; a smaller windows.
3. Final: composite of best per-source configs, re-scored once to confirm.
