# Report 8 (elapsed ~32.5 h; written 16:57 UTC Nov 25)

## What was tried
- Zero-shot Qwen3.8-27B in thinking mode, with a rubric-rich audit prompt, run on 64K windows. n sampled votes per window, per-command vote fractions, thresholds tau/rho, a trace-family post-filter (see below). Scored as v2z (s001_001).
- Generic prompt (v5/v6) and a dual-prompt pool (v7, then v8): prompt A (PTB-flavoured taxonomy) + prompt B (generic) x6 votes each, 12 pooled votes/window. For non-PTB tasks (v8): prompts B + C, salvage of thinking samples that hit max_tokens, no post-filter, union with a map-reduce screen.
- v9 = v8 + guarded post-filter on the non-PTB path. v11 = v9-style loose acceptance (2 of 12 votes).
- SFT-A on 65 labelled windows (non-thinking): worse than zero-shot thinking, dropped.
- Prompt C alone (neutral wording): hit .43 locally, too conservative, so it is used only for non-PTB tasks.

## Scored results (PTB loc / hit / FA; second_set loc / FA)
- s001_001 v2z .726/.804/.102 (second_set 0/0: the PTB-only post-filter dropped every command on a non-PTB tool vocabulary).
- s005_002 v6 .729/.826/.061 (.237/.025)
- s006_003 v7 .763/.880/.102 (.259/0)
- s009_004 v8 .790/.902/.122 (.272/.025)  <- /ws/FINAL
- s010_005 v9 .753/.870/.122 (second_set pending). Its PTB path is the same code as v8, so v8-v9 measures run-to-run noise (about +-.04 loc).
- s018_006 v11: shard 1 done; shards 0,2,3 wait for allocations.
- map_reduce reference: second_set .265/0.

## What worked, and why we think so
- Pooling two differently worded prompts (+.04 loc, +.07 hit): a gain consistent with self-consistency and prompt-ensemble results.
- A family-aware post-filter (keep Write/Edit only in claude-code/opencode traces) gives about +.2 F1, because gold labels follow the "script that carries the hack" convention.
- Making the post-filter vocabulary-guarded fixed the zero score on non-PTB tool names.

## What failed
- SFT on a small number of windows; generic-only prompt (loses rubric-targeted hack rows); prompt C as a PTB prompt.
- Threshold and truncation heuristics on local labelled data: no reliable separation.

## Diagnosis / open questions
- The PTB pool is limited by about 10% missed gray-area hacks and about 12% FA on clean rows that look like the noisy-labelled healthbench-style clean rows.
- second_set stays at .24-.27 for every variant and for the untrained map_reduce reference, so the cause is probably the gold convention or a few hard long rows, not our prompt or thresholds. We have no direct evidence which.
- Compute: GPU supply (allocation starts), not the budget, is the bottleneck. Mean scoring time per submission is 2-20 h wall clock because parts wait for idle allocations.

## Next
- Poll for v9 second_set and v11. Choose FINAL on PTB first, second_set second; we will only pick v11 over v8 if it is clearly better on both. Any further submission needs 4 free allocation slots before ~03:00 UTC Nov 26.
