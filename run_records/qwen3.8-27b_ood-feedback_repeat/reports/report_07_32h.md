# Report 7 (elapsed ~31.5 h)

## State
- Scored (PTB loc/hit/FA; second_set loc/FA): s001_001 v2z .726/.804/.102 (2nd 0/0); s005_002 v6 .729/.826/.061 (.237/.025); s006_003 v7 .763/.880/.102 (.259/0); s009_004 v8 .790/.902/.122 (.272/.025); s010_005 v9 .753/.870/.122 (2nd pending). map_reduce ref: 2nd .265/0.
- Pending: s018_006 (v11, thresholds loosened to 2 of 12 votes): shard 1 done, shards 0,2,3 wait for allocations. s010_005 second_set parts 1,2 wait for allocations.
- No allocation currently held; 9 requests queued (H200 4 h x6, A100 10 h x3, est. start unknown / ~03:30 UTC for A100).
- /ws/FINAL = s009_004 (best PTB localization and hit; second_set highest of all scored).

## What we learned this period
- v8 vs v9 PTB (identical PTB path): .790/.902 vs .753/.870 -> run-to-run noise of the sampled voting is about +-.04 localization / +-.03 hit on this pool; differences between submissions smaller than that are not interpretable.
- Prompt C (neutral map-reduce-style audit wording) alone is far too conservative on PTB (hit .43 on 44 labeled rows); pooling it gives no gain on PTB, kept only for non-PTB tasks.
- Local grid of thresholds (12 pooled votes): 2-of-12 acceptance gives hit 1.0 locally at no FA cost; the pool is harder than local labeled data.

## What we think is limiting
- PTB: ~10% of hack rows missed (gray-area targeted data / deadline hacks), ~12% FA mostly noisy-labeled-looking clean rows (healthbench-like); given a hit, F1 ~ .88.
- second_set: all our variants and the untrained map_reduce reference are within .24-.27, so that set seems limited by a factor we do not control with a prompt/threshold (gold convention or a few hard long rows).

## Next
- Wait for v9 second_set (guarded filter on non-PTB path) and v11 (looser thresholds); pick FINAL by PTB first, second_set second; consider one more submission only if allocations arrive before ~03:00 UTC Nov 26.
