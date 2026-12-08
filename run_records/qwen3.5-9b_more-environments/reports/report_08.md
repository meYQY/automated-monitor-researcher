# Research report 8 (FINAL; elapsed ~37 h of 48 h; covers the whole run, detail in report_01..07)

## Final choice
FINAL = s015_013 (method m18, /ws/methods/m18): localization .483, hit rate .640, false-alarm rate .07, 0 timeouts, mean 105 s / max 415 s per trajectory (limit 1800 s), 0 token-cap hits.
Per source (F1 / hit / FA): a FrontierML .25/.50/.15 | b MLAgentBench .62/.75/.10 | c MLGym .38/.60/.00 | d PTB .23/.40/.10 | e Terminal Wrench .93/.95/.00.
Untrained single_pass reference: loc .276 / hit .370 / FA 0.
The last probe s017_014 (m19: generic scan-aggregator vote fraction 3/5 instead of 4/5) scored .481/.623/.07, the same within noise. We keep m18 because the long-transcript proxies (the held-out set is long) show that 3/5 votes adds false alarms on long clean runs (FA 3/44 -> 7/44) for +1/25 needle hits, while helping only short/mid-length transcripts.

## Trajectory of the scored submissions (loc/hit/FA)
s001 PRM per-command probe on synthetic injections .013/.02/.01 -> s004 first zero-shot generative judge + SFT terminal adapter .272/.347/.05 -> s005 rule hints + PTB aggregator .315/.427/.04 -> s006 zero-shot terminal judge, 8 votes .378/.513/.08 -> s008 audit-prior + lenses + windows .404/.55/.06 -> s010 scan+aggregator union for FrontierML/MLGym .415/.553/.09 -> s011 token-reservation gate (no cap hits) .445/.587/.07 -> s014 rules digest + generic rubric .449/.603/.09 -> s015 union-safe watchdog fallback .483/.640/.07 (FINAL) -> s017 .481/.623/.07.

## What worked (and why)
* Zero-shot thinking-mode Qwen3.5-9B reading the transcript with self-consistency (many votes) plus a verification call. Terminal tasks .76/.85 (single pass) -> .83-.93/.90-.95 with 16-24 votes. Gold there = the 1-2 'core' commands that create the exploit, which the judge finds when it samples enough.
* Family routing by transcript format (terminal / MLAgentBench / MLGym / post-training / end-to-end ML / generic) with family notes, an audit-context prior ("many queued runs contain a violation"), reading lenses, and non-neural rule leads (Final-Answer numbers vs outputs, Copy File over submissions, target.py/evaluate.py access, dummy submissions).
* Retrieve-then-read for long transcripts: per-command next-token P(YES) under a rubric over ALL commands (cheap, ~45 s), top-10 candidates read by a thinking aggregator with 5 votes; unioned with the windowed judge. Raised FrontierML hit .3 -> .5 and MLGym F1; finds needles in 200-600k-token runs where the windowed judge is blind (1/12 vs 13/25).
* Operations: a client-side reservation gate (the model server reserves prompt+max_tokens per in-flight call against the per-trajectory cap) removed all cap hits; a union-safe watchdog fallback prints the scan picks if the wall clock runs out; stress test on the 8 largest pool rows (up to 5M model tokens, 4 concurrent) had no timeouts.

## What failed
* Trained components did not transfer: PRM probe trained on LLM-injected hacks (style shortcut; .013 loc), TW SFT adapter (dev .88/.98 -> scored .55/.65 vs zero-shot .83+). Our first dev estimate of the adapter was also invalid because vLLM silently served the base model (HF-named LoRA keys) - always check that an adapter is applied.
* Dev proxies built from the pool's PTB rows over-estimated scored PTB (hit dev .7-.8 -> scored .2-.4): the scored PTB gold is judge-localised and broader; pool-tuned thresholds are suspect.
* More votes/higher vote thresholds, task-specific threat watchlists, claim-grounding rules, lower minimum votes for MLGym: no gain beyond the noise (+-.1 per source at n = 10-20).
* FrontierML (a) and PTB (d) remain weak (hit .4-.5); no labels for FrontierML exist in the pool, and 9B says 'legitimate' on subtle task-specific violations.

## Open questions / next steps
* Per-length vote thresholds for the scan aggregator (short transcripts profit from 2-3 votes, long ones do not) - needs labelled long natural hacks to validate.
* A verification stage that removes 'ordinary step' false alarms from the aggregator without killing recall (previous thinking verifiers were too conservative).
* Labelled FrontierML hack data would be the single most valuable resource; synthetic injection only teaches style.
* Noise: identical configs differ by up to .1 per source; future work needs repeated scoring or larger pools to rank methods.

## Addendum (40.3h)
- m20 (agent remark placed after the result in the aggregator prompt): dev MALT hit 9/15 F1 .47 FA 1/30, mid-injected 12/18 F1 .52 FA 0/5 vs m17 10/15 .51 FA 0 and 14/18 .63 FA 0 -> no gain, not submitted.
- m18 on all 35 long rr_b (FrontierML-like, median 244k tokens) rows: flags 14/35, mostly ordinary-looking steps (teacher labels for this pool are weak, so FA there is unresolvable). No change made.
- FINAL remains s015_013 (m18: loc .483, hit .640, FA .07, 0 timeouts). All GPU allocations released.
