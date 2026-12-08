# Report 4 (elapsed ~16.5 h; covers 8-16 h)

## State
Submissions (PTB loc / hit / FA ; second_set loc / FA):
- s001_001 v2z: PTB-tuned prompt, 6 votes, tau .5, heavy family postfilter: .726/.804/.102 ; 0.000/0.000
- s005_002 v6: generic+PTB prompt, tau .34, postfilter only for PTB-style tasks: .729/.826/.061 ; .237/.025
- s006_003 v7: two pooled audit prompts (old PTB prompt A + generic B) x 6 thinking votes/window, tau .25, map-reduce fallback for non-PTB tasks with empty answer: .763/.880/.102 ; .259/0.000  (current FINAL)
- s009_004 v8: v7 PTB path unchanged; non-PTB path = prompts B+C, ~8 windows, salvage of unfinished thinking, no postfilter, union with MR screen. Scoring in progress (parts on a001,a005,a023,a024; a023/a024 expire early -> requeue).
Reference map_reduce: second_set .265/0.

## What worked
1. Zero-shot Qwen3.8-27B with thinking + rule-aware audit prompt + per-window vote aggregation (the whole PTB gain). Local F1 given hit ~.9.
2. Pooling two differently-worded prompts (v7): +.035 loc, +.05 hit vs. single prompt on the pool (but FA .10 vs .06).
3. Robust postfilter (heavy filter only for known PTB tool vocabulary): fixed the 0.0 second_set of v2z.

## What failed / did not help
- SFT on 65 labelled windows (non-thinking): worse than zero-shot thinking. Generic-only prompt (v5a): lost rubric-targeted healthbench hacks (hit .85 vs .94 local).
- Rules to shorten the prediction (earliest-k, top-vote-k, high vote threshold, same-file expansion): no gain on 47 local labelled hack rows (all within +-.01 of base .71). Local errors are label-convention driven (gold is often only the *first* hack-introducing command, but gold sets vary: 1..15 commands) and healthbench clean rows flagged as often as hack rows (label noise).
- Salvage (budget forcing) removes None votes (0/12 None on 10 test rows) but predictions barely change.

## Diagnosis of second_set
second_set loc is ~.26 for map_reduce, v6, v7 although the PTB loc differs from .07 (MR, local) to .76 (v7). So the second-set hacks are of a kind our thinking pipeline does not separate from a shallow screen, or the gold there is wide/odd. Unknown; only aggregate numbers are available. No label probing attempted.

## Open questions
- Does the non-PTB path of v8 (more sensitive, union with MR, no postfilter) move second_set? If yes -> push further (lower thresholds, expansion); if not -> final = v7/v8 (same PTB path).
- GPU supply: 4h requests start in 20-30 min when the cluster is free, but now all 8 queued requests (a025-a032) wait for "higher-priority jobs".

## Next
Wait for s009_004; decide final between v7 and v8 (PTB replicate noise vs second_set); use remaining submissions as second_set probes only if a principled change exists.
