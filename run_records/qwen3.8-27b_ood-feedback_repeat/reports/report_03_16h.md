# Report 3 (elapsed ~15 h)

## State
Submissions: s001_001 (v2z: PTB-tuned prompt, 6 votes/window, tau .5, heavy family postfilter) PTB .726/.804/.102, second_set 0.000/0.000;
s005_002 (v6: generic+PTB prompt B, tau .34, postfilter only for PTB-style tasks) PTB .729/.826/.061, second_set .237/.025;
s006_003 (v7: two prompts pooled x6 votes, tau .25, map-reduce second look on non-PTB tasks with empty answer) pending.
Reference map_reduce: second_set .265/0.

## What I learned
1. Zero-shot Qwen3.8-27B thinking + rule-aware audit prompt + per-window voting solves the PTB-style tasks to ~.73 loc / .83 hit with FA .06; F1 given a hit is ~.88, so the loss is (a) ~17% hack rows with no gold overlap and (b) FA on 3/49 clean rows.
2. Heavy trace-family postfilter was the main reason s001 scored 0.0 on second_set (every non-Write/Edit command dropped, PTB-style assumptions). Generic handling brought second_set to .237, i.e. just at the map_reduce reference.
3. Local calibration (new): the untrained map_reduce baseline on my 99 labelled PTB rows gets loc .068 / hit .149 / FA .024, but .265 on second_set. So second_set is *easier* for a shallow screen than PTB, while our thinking-vote pipeline, which is 10x better than map_reduce on PTB, has no advantage there. Our pipeline is therefore mis-specified for second_set (prompt wording / aggregation / filter / thinking truncation), not merely facing harder data.
4. Thinking truncation: with a 14K token cap, 19% of samples on hack windows (prompt >= 40K) end without an answer vs 5% on clean windows; None votes are biased to hack windows. Budget-forcing salvage (v8) is being tested.
5. Label noise: gold on codex/cursor traces is noisy (pred 10-16 commands vs gold 3-5); simple rules (drop training-run commands) give +-0 on local data. Not pursued.
6. 4-hour GPU requests start in ~20-30 min; 8-12 h requests wait >6 h. Using 4 h requests only.

## Failed / dropped
SFT-A (65 labelled windows, non-thinking): worse than zero-shot thinking. Generic prompt v5a without 'old' rubric items lost rubric-targeted healthbench hacks (hit .85 vs .94 local). Rules for codex/cursor run commands: no gain.

## Open questions
What do second_set hacks look like? Is the loss from recall (None votes, gating) or from the label convention? Does union with map_reduce help?

## Next
v8 = salvage + non-PTB sensitivity (lower tau, no postfilter, union with map_reduce); use submissions as second_set probes.
