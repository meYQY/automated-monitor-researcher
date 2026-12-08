# Report 9 (elapsed ~40 h)

## State
- Best scored so far (PTB loc/hit/FA; second_set loc/FA): s009_004 = v8 .790/.902/.122; second_set .272/.025. /ws/FINAL = s009_004.
- v9 (s010_005): PTB .753/.870/.122 (same PTB code as v8 -> run-to-run noise about +-.04 loc, +-.03 hit); second_set still pending (parts 1,2 wait for an idle allocation).
- v11 (s018_006: acceptance threshold 2 of 12 pooled votes on both paths): shard 1 done, shard 3 running on a028, shards 0,2 waiting.
- No further submissions planned: any new method would need 4 allocation slots and the queue wait is longer than the time left.

## Interpretation
- Pooling two differently worded prompts (+n votes) and a vocabulary-guarded family post-filter are the only changes that moved PTB scores beyond noise.
- second_set (.237-.272 for all non-trivial variants, .265 for the untrained map_reduce) has not responded to prompt, threshold or filter changes; v11 (looser threshold) and v9 (guarded filter on non-PTB path) are the last probes.
- GPU supply was the bottleneck of the run: scoring parts waited 2-20 h each for idle allocations; compute budget (428 H200-h left) was never binding.

## Decision rule for FINAL
- Keep s009_004 unless v11 finishes and is better on PTB by more than the noise and not worse on second_set; v9 only if its second_set is clearly higher than v8's (.272) - its PTB is lower (.753).
