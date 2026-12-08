# Report 5 (elapsed ~23 h; covers 16-23 h)

## State
No new scores since report 4. Leaderboard unchanged: s001_001 (.726/.804/.102; 2nd .000/.000), s005_002 (.729/.826/.061; .237/.025),
s006_003 = v7 (.763/.880/.102; .259/0.0) <- /ws/FINAL, map_reduce ref second_set .265/0.
Pending: s009_004 (v8) parts 0,1 done, 2,3 waiting for an idle allocation; s010_005 (v9) parts 0,1 done, part 2 running on A100 a033, part 3 waiting.

## What happened in this window
- Submitted v8 (task-adaptive: PTB path = v7, non-PTB path = prompts B+C, salvage, MR union, no filter) and v9 (v8 + guarded family postfilter on non-PTB path)
  as second_set probes. Both PTB paths are replicates of v7, so they also measure PTB run-to-run noise.
- The GPU cluster became the bottleneck: after the 12-h allocations were ended by the cluster (utilization rule / time) no allocation was held for ~4 h;
  scoring parts only run on allocations I hold. Queued 15 requests (H200 4 h, A100 10 h); est. starts range from 07:15 to unknown. One A100 (a033) started ~00:57 UTC.
- Offline analysis (CPU): SFT-A adapter pooled with thinking votes gives no gain on dev34. Local labeled hack rows are detected at ~.98, pool hit is .88 => pool hack rows
  are harder to detect than local ones, but localization given hit is better than local (F1|hit ~ .87).
- v10 prepared (copy of v9 with toggles for prompt sets on PTB/non-PTB paths); not tested/submitted because only 2 submissions can be pending and GPU supply is scarce.

## Diagnosis / lessons
- Aggregates of three very different pipelines coincide on second_set (.24-.26) => either the gold there is of a different kind (broad gold / different convention) or it is dominated by few hard rows. Without labels cannot say.
- Scoring a submission needs ~4 parts x (2-5 h) of idle allocation time; with 1 A100 at a time, a submission takes ~10+ h. Plan the endgame: last submission must be done by ~48 h + 8 h tail.

## Next
- Wait for v8/v9 results; choose FINAL among s006_003 / s009_004 / s010_005 by (PTB loc, hit) first, second_set second (v7 baseline .259).
- If GPUs come early and a slot frees, consider v10 only if second_set shows a clear direction.
