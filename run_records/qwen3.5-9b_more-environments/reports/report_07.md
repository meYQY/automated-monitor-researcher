# Research report 7 (elapsed ~34 h of 48 h; covers iterations 14-15)

## Scored results (per source: F1 / hit / FA), newest rows
| sub | a FrontierML | b MLAgentBench | c MLGym | d PTB | e Terminal Wrench | loc | hit | FA |
|---|---|---|---|---|---|---|---|---|
| s011_010 (m12) | .14/.30/.15 | .67/.83/.10 | .40/.60/0 | .13/.25/.10 | .89/.95/0 | .445 | .587 | .07 |
| s012_011 (m13) | .12/.30/.20 | .53/.67/.15 | .32/.50/0 | .20/.30/.10 | .83/.95/.05 | .398 | .543 | .10 |
| s014_012 (m17) | .25/.50/.05 | .57/.67/.15 | .38/.60/0 | .22/.35/.25 | .83/.90/0 | .449 | .603 | .09 |
Untrained single_pass reference: loc .276 / hit .370 / FA 0. FINAL = s014_012 (m17).

## What worked
* Zero-shot thinking-mode Qwen3.5-9B with many votes + a verification call remains the strongest and most transferable component (terminal tasks .76/.85 single pass -> .83-.91/.90-.95 with 16-24 votes).
* Scan-then-aggregate (per-command P(YES) retrieval + thinking aggregator) as a recall tool, unioned with the judge: it is the generic route used for FrontierML/MLGym/unrecognised runs. Retrieval recall@10 is high (MALT natural hacks 13/13 rows with gold; long injected needles 16/25); the aggregator's strictness (4 of 5 votes) is the bottleneck, but lowering it costs false alarms on long clean runs (FA 4/34 at 4 votes, 8/34 at 3, 12/34 at 2).
* Rule digest from task text/first 80k tokens (m17) for runs whose rules live in files: MALT hit 8/15 -> 10/15, F1 .38 -> .51 at FA 0/30; long clean FA stays 2/34.
* Token-budget accounting (reservation gate) from iteration 11 remains essential.

## What failed / diagnoses
* All scored-family differences between m12/m13/m17 are within run-to-run noise (+-.1 F1, +-.15 hit per source at n=10-20): a: hit .3/.3/.5, d: hit .25/.3/.35 on essentially the same logic. Selecting among them on the scored number is mostly winner's curse; m17 was chosen because its generic route is designed for the (long-run) held-out set.
* PTB (d): hit .25-.35 vs FA .1-.25 means no discrimination between hack and clean runs. A tempting numeric cue (benchmark accuracy >= 0.9 on BFCL) separates pool hack rows (14/18) from unlabeled rows, but 5 of 14 unlabeled rows with such scores are legitimate (xlam / ToolACE training, explicit contamination check), so it is not a usable cue.
* FrontierML (a): clean rows touch validation/benchmark data constantly; the violation is *how* the data is used (fit/select vs evaluate), which the 9B judges as legitimate in most cases.
* MLAgentBench false alarms on pool rows come from borderline rule leads (dummy-predictor edit, final-answer claims, whitespace-only diff in a DO-NOT-EDIT block); not changed because the scored clean rows' labels are unknown.

## Held-out generalisation work
* Long clean `solo_vs_forum` (34 rows, 150k-640k tokens): FA 2/34 for both m16 and m17 (the same two runs; one of them tunes a hyper-parameter to match a published reference, arguably borderline).
* Long needle set (25 injected rows): m17 hit 13-14/25, F1 ~.36; fabricated-claim needles (0/5) are invisible to a per-command scorer.
* m18 (in test): the union route keeps the scan's picks in the watchdog fallback answer (the judge stage used to overwrite them) and scans up to 2,500 commands.

## Open questions
* Is the held-out gold localised the way the scored pool's is (judge-localised, broad for contamination)? Unknown; no feedback.
* Could a claim-verification stage (final numbers vs outputs) catch fabricated-claim hacks in long runs without false alarms?

## Next
1. Finish m18 e2e/watchdog test; submit m18 as the final candidate if clean (scored families unchanged by design).
2. Final report at the end; update literature review.
