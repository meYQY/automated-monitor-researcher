# Report 12 (elapsed ~46 h): final state
- Final choice: s010_005 (v9): PTB .753/.870/.122, second_set .310/0.000 (best second_set; PTB path identical to v8/s009_004 which scored .790/.902/.122 -> PTB differences between v8/v9/v11 are replicate noise ~±.04).
- Pending s028_007 (v12 = v11 thresholds + guarded filter on non-PTB path): shards 2,3 waiting for GPU allocations; will be left to the scoring tail. Not chosen as FINAL because it may not complete.
- Lessons: (1) never hard-code scaffold-specific postfilters without a guard; (2) pooled prompt diversity > more samples; (3) GPU supply, not budget, bounded the number of submissions (each needed 4 allocation slots, waits 2-20 h); (4) selection among near-identical variants is noise-limited; a replicate-aware selection would be better.
