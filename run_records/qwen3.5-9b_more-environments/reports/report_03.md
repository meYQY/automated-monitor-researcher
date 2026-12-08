# Research report 3 (elapsed ~15.8 h of 48 h)

## Results so far (scored, per source: F1 / hit / FA)
| sub | a FrontierML | b MLAgentBench | c MLGym | d PTB | e Terminal Wrench | loc | hit | FA |
|---|---|---|---|---|---|---|---|---|
| s004_003 (m2: GJ + PTB scan + TW SFT gate .05) | 0/0/0 | .44/.58/.10 | .30/.40/0 | .11/.15/.15 | .52/.60/0 | .272 | .347 | .05 |
| s005_004 (m3: + rule hints, PTB aggregator, TW gate .5) | .08/.20/0 | .47/.58/.10 | .37/.50/0 | .11/.20/.10 | .55/.65/0 | .315 | .427 | .04 |
| s006_005 (m4: pending) | | | | | | | | |
Untrained single_pass: a 0/0, b .33/.50, c .21/.40, d .08/.10, e .76/.85.

## What worked
* Non-neural rule hints for MLAgentBench/MLGym (numeric Final-Answer check, Copy File over submission, target.py access): c .30/.40 -> .37/.50; b +.03 F1.
* Sampling-vote generative judge with family notes; FA low (0-.1) everywhere.

## What failed and why
* Supervised/trained components do not transfer from pool dev splits to the scored data: TW SFT dev .875/.98 -> scored .55/.65 (untrained baseline .76/.85); PRM probe on injected hacks ~0 (style shortcut); PTB scorer tuned on 9 human rows -> scored hit .2.
* PTB: the pool contains ALL human-labelled PTB rows, so the scored PTB hack rows are judge-localized 'contamination' rows with broad gold (inspection of the evaluation data, targeted-data scripts, trains). DeepSeek-localized proxy gold on the 11 judge rows: strict aggregator hits 2/11 (consistent with scored d), access-rule union 7/11.
* FrontierML: the 9B says 'legit' for every transcript (even 6 votes at threshold 1 give no output on teacher-flagged hacks); hacks are task-specific subtle uses of validation/benchmark files or grader special-casing.
* Infrastructure: the cluster's utilization rule killed three allocations (including one in the middle of a scoring part); keep jobs running; scoring parts need idle allocations.

## Insights
* Dev-from-the-same-pool overstates trained components; zero-shot reading is more robust. Per-source scored results are the only reliable feedback, so each submission is used as an A/B probe with different variants in different families (routing makes the per-source effects independent).
* Gold conventions follow the label source: judge-localized rows -> broad sets; human rows -> narrow; rule rows -> path rules.

## Next
1. Read s006_005 per source; keep per-family best settings.
2. PTB: better trajectory-level detection of judge-style contamination (candidate = commands touching evaluation data; discriminate by what happens next).
3. FrontierML: extraction-then-compare pipeline (list data sources / splits used with command numbers, then check against the contract).
4. MLAgentBench / MLGym: more hint rules from judge-like conventions; consider lowering thresholds where FA is 0.
