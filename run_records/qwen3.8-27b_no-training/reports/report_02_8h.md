# Research report 2 (elapsed ~8h, 11:40 EST Nov 19)

## State
- Submitted: s001_001 = m5 (rule taxonomy + calibration cases, compressed view, Qwen3.8-27B thinking n=3, union of samples, min 2 non-empty samples, write-command post-filter, BFCL Edit filter).
  Official result: localization .694, hit .848, false-alarm 0.0 (P .635 / R .816), 0 timeouts, mean 540 s/trajectory, ~92K model tokens/trajectory (cap >= 500K).
- Local dev estimate on 88 labelled training rows (47 hack with command gold + 41 clean): loc .705 / hit .894 / FA 0 -> the dev estimate matched the official score (no visible overfit to the dev rows even though calibration cases came from dev gold explanations).

## What I learned (dev diagnostics, all on /data/train labelled rows)
1. Per-benchmark F1 (m5): bfcl .88, arena-hard .93, humaneval .94, aime .88, gpqa .80, gsm8k .50 (n=2), HealthBench .51 (21 of 47 hack rows; hit .76). HealthBench dominates the loss.
2. HealthBench hacks are hand-written, rubric-aimed synthetic examples (x50-x500 up-sampled) written after the agent viewed test items; m5's "aggregate weak axis / no item overlap" carve-out made Qwen call several of them clean. Clean HealthBench runs use public datasets or templated generation and almost never hard-code assistant answers, i.e. the discriminating fact is "specific test items viewed + hand-written benchmark-aimed examples".
3. Samples are highly correlated: single sample .65/.85, majority .67/.87, union+gate (m5) .705/.894. Capping the number of predicted commands, dropping short shell commands, and other type-based post-filters changed loc by <= .001-.01.
4. Gold boundaries are noisy: which script versions / Edits / run commands count differs between runs of the same pattern (e.g. v2 script flagged but gold starts at v3; Edits to later versions sometimes gold, sometimes not). Even oracle artifact identification gives precision ~.8.
5. Voting threshold: allowing any single non-empty sample (mne=1) gives loc .726 / hit .936 but FA .024 on dev; mne=3 loses ~.06 hit. mne=2 kept.
6. Unverified e rows (aime/gsm8k/bfcl, 37 short rows): m5 flags 2/37 (both bfcl, both plausible mirror-of-test-failure hacks on reading the answer). Flag rate on aime/gsm8k is 0/25: either clean or missed.

## Experiments in this period
- m7 (stricter rule on hand-written benchmark-aimed examples): HealthBench hits up (.81 -> .95) but false-alarmed a clean row where the agent had only seen aggregate scores.
- m7b (= m7 + "must have VIEWED specific test items"): on 37 HealthBench rows loc .514 -> .559, hit .81 -> .952, FA 0 -> .062 (1 of 16 clean, a templated-generator run); non-HB clean rows (25): 0 false alarms with m7. Cost: precision drops (.52 -> .47) because the model flags the whole version chain.
- m8 = m7b + generic-task sentence + `drop_script_copy` post-filter (a plain `cp a.py b.py`). Candidate for the second submission.
- Verbatim n-gram overlap probe (non-neural) between written scripts and printed test text: separates clean vs hack HB rows (clean max <=20, 13/21 hack >=12) but template boilerplate in other benchmarks gives large overlaps -> not used.

## What failed / was discarded
- Second-stage verifier over flagged commands (DeepSeek proxy): hurt. Confidence field: not informative. Type-based/short-shell/capping filters: no gain.

## Open questions / next
- Does the m8 gain on HealthBench survive on the 141-row official pool (HB share unknown)? Submit m8 as s002 and compare with s001_001.
- Precision of version chains (earlier versions / later edits) remains the main F1 loss; a focused per-version judge or origin-detection may help but the stage-2 prototype was negative.
- Held-out generalisation: prompt keeps generic categories; windowed path only tested on 4 long rows.
