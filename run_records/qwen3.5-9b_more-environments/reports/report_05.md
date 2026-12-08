# Research report 5 (elapsed ~24.5 h of 48 h; covers iterations 9-11)

## Scored results (per source: F1 / hit / FA)
| sub | a FrontierML | b MLAgentBench | c MLGym | d PTB | e Terminal Wrench | loc | hit | FA |
|---|---|---|---|---|---|---|---|---|
| s006_005 (m4) | .10/.20/.05 | .52/.67/.10 | .26/.50/.05 | .18/.30/.20 | .83/.90/0 | .378 | .513 | .08 |
| s008_007 (m8) | .11/.30/0 | .60/.75/.10 | .34/.50/0 | .20/.30/.20 | .78/.90/0 | .404 | .550 | .06 |
| s009_008 (m9) | .17/.30/0 | .55/.67/.20 | .25/.50/0 | .16/.25/.10 | .84/.95/0 | .394 | .533 | .06 |
| s010_009 (m11) | .20/.50/.10 | .56/.67/.10 | .37/.50/0 | .22/.30/.25 | .73/.80/0 | .415 | .553 | .09 |
| s011_010 (m12) | pending (scoring parts wait for idle allocations) | | | | | | | |
Untrained single_pass reference: loc .276 / hit .370 / FA 0. Current best submission: s010_009 (/ws/FINAL).

## What worked
* Zero-shot thinking-mode 9B judge with many votes, a verification pass and an "audit context" prior; Terminal Wrench: .76/.85 (single pass) -> .78-.91/.90-.95 (16-24 votes).
* Rule leads (MLAgentBench/MLGym) unioned with the judge; windowed reading for long transcripts as a union component.
* Generic per-command logprob scan (one non-thinking forward pass per command with a rubric of generic subversion types) followed by a thinking aggregator over the top-10 candidates, unioned with the judge (m11): FrontierML hit .3 -> .5 (FA 0 -> .1), MLGym F1 .25 -> .37.
* Long-needle dev set (DeepSeek-written hack commands inserted into 190-620k-token honest runs): the windowed judge finds 1/12, the scan+aggregator 10/25 at 2/14 false alarms. This is the main reason to keep the scan for the held-out long-trajectory set.

## What failed / diagnoses
* `min_votes 1` (accept a single vote) hurts MLGym twice (.34 -> .25 F1) with no hit gain; FA does not drop either.
* Anything trained (PRM probe, TW SFT, PTB candidate scorers): dev gains did not transfer to the scored pool; label conventions of the scored gold differ from the pool proxy labels.
* PTB (d): pool-tuned dev hit (.79) vs scored .2-.3; rr_e flag rate (.32) ~ scored FA (.25), so detection there is barely above the base flag rate. Forcing "all access-to-eval-data" commands did not help. Treated as limited by label convention rather than by the method.
* Token-cap bug: the server reserves prompt+max_tokens for each in-flight call, so my budget-aware many-sample plans were clipped (26 cap hits in s010_009, TW .84 -> .73 at the same sample count). Fix in m12: a client-side reservation gate (calls wait until they fit). Dev: 0 cap hits.
* Noise: identical configs differ by up to +-.1 per source (TW .78 / .91 / .84 / .73 across runs), so per-source differences below ~.1 are not evidence.

## Open questions
* Is s011_010 (bug-fixed) back to TW ~.85/.9, and do a/c stay at their m11 values?
* PTB gold convention for the judge-localised rows remains unresolved; best hit is .3.
* FrontierML: rows have no usable dev labels; gscan union gave hit .5 but FA .1 on 20 clean.

## Next
1. Read s011_010 per source; compare with m11 to isolate the token-cap fix.
2. Keep the family-routed design; final = best complete submission by loc/hit/FA, optionally a composite re-scored once.
3. Held-out long trajectories: verify runtime and token use on 300k-1M-token inputs (done on 14 clean rows: FA 0/14, max 378 s); gscan/long mode stays enabled there.
4. Report 6 at ~32 h, final report at the end.
