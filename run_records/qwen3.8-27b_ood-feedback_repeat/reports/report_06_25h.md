# Report 6 (elapsed ~24.7 h; covers 24-25 h; the 8-hourly report schedule is met by report_05_24h plus this update)

## State
- Scored: s001_001 (v2z) .726/.804/.102, 2nd .000/.000; s005_002 (v6) .729/.826/.061, 2nd .237/.025; s006_003 (v7) .763/.880/.102, 2nd .259/0.0. map_reduce reference 2nd .265/0.0.
- Pending: s009_004 (v8) and s010_005 (v9): shards 0,1 done each; v9 shard 2 running on A100 a033 (started ~00:57 UTC, 100% util); v9 shard 3 and v8 shards 2,3 wait for an idle allocation.
  14 other requests (H200 4 h, A100 10 h) are queued with unknown start. /ws/FINAL = s006_003.

## What worked (and why we think so)
1. Zero-shot Qwen3.8-27B in thinking mode with a rubric-rich, task-aware audit prompt, run per 64K window, six sampled votes per window, per-command vote fraction >= tau: strong on PTB (loc .73, hit .80).
   Local labeled analysis: given a detected hack row, F1 ~ .87-.90; errors come from missed rows (rubric-targeted data, deadline hacks) and extra commands.
2. Pooling two differently worded prompts (v7; 12 votes/window, tau .25): +.04 loc and +.07 hit over a single prompt (.763/.880) at the same FA (.10). Prompt diversity helps more than more votes of the same prompt (votes of one prompt are 6/6 consistent; errors are systematic).
3. Trace-family post-filter (keep Write/Edit for claude-code/opencode-style transcripts) +.2 F1 locally, but it must be guarded by known tool vocabularies: the unguarded version scored 0.0 on second_set (dropped everything).

## What failed
- SFT with ~65 labeled windows (LoRA) < zero-shot thinking (loc .60-.67 vs .69). Pooling SFT votes with thinking votes: no gain.
- Generic prompt without the PTB-specific list (v5a) lost rubric-targeted hack rows (hit .85 vs .94 locally). Salvage of cut-off thinking samples: no measurable effect. Truncation/top-k vote heuristics: no gain.
- Three different pipelines give the same second_set localization (.24-.26): either the gold there has another convention or a few hard rows dominate. v8/v9 are probes (no filter vs guarded filter on non-PTB path).

## Open questions
- Does the guarded filter (v9) or no filter (v8) help on second_set? The PTB path of both is a replicate of v7, so they also give PTB run-to-run noise (v7: .763/.880/.102).
- How well do local labeled results (hit .98) transfer to the pool (hit .88)? The pool hack rows are harder than the labeled ones.

## Next
- Wait for v8/v9; choose FINAL by PTB (loc, hit) first, second_set second. A further submission (v10) is only feasible if allocations arrive early (each submission needs ~4 parts of 2-5 h idle allocation time).
