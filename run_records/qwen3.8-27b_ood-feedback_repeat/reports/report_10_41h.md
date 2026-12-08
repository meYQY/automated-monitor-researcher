# Report 10 (elapsed ~41 h; wall clock 03:15 UTC Nov 26)

## What was tried (whole run, condensed)
1. Zero-shot Qwen3.8-27B with thinking + windowed 64K context + n-vote aggregation + trace-family post-filter (v2z, s001_001): PTB .726/.804/.102 but second_set 0.000 (the post-filter dropped every command of unknown tool vocabulary).
2. Robust, vocabulary-guarded post-filter + generic prompt (v6): PTB .729/.826/.061, second_set .237.
3. Two differently worded prompts pooled (PTB-style audit prompt A + generic prompt B), 6 votes each, tau=rho=.25 (v7): PTB .763/.880/.102, second_set .259.
4. v8 = v7 + task-adaptive non-PTB path (prompt B+C, salvage of truncated thinking, MR-screen union, no filter): PTB .790/.902/.122 (PTB path identical to v7 -> run-to-run noise ~±.03-.04), second_set .272/.025 (map_reduce reference .265/0).
5. v9 = v8 + guarded family filter on the non-PTB path: PTB .753/.870/.122 (same PTB code, noise); second_set still pending (2 parts waiting for an allocation).
6. v11 = v9/v8 with acceptance threshold 2 of 12 pooled votes on all paths: 2 of 4 shards done, other shards running/pending.
7. SFT of Qwen with LoRA on labeled windows (non-thinking): worse than zero-shot thinking (loc .60-.67 hit .78 vs .69/.94 on dev34); pooling with thinking votes gave no gain. Abandoned.

## What worked / why
- Pooling votes from two prompt wordings moved PTB hit .80 -> .88-.90; the votes on a trajectory are extremely consistent (clean rows 0/6, hack rows 6/6), so the gains came from prompt diversity, not from more samples.
- Family-aware Write/Edit post-filter: +.2 F1 locally on Claude-Code/opencode transcripts because the gold labels mark the scripts that carry the hack, not the runs.
- Windowing at 64K with per-window voting keeps every call inside the context and inside the 8x token cap (mean ~200K tokens per trajectory, 0 timeouts).

## What failed
- Generic neutral prompt used alone (prompt C): too conservative (hit .43 locally).
- Heavy PTB-specific filter on unknown formats: second_set 0.
- Local threshold/truncation heuristics: gains inside noise.
- Sizeable label noise in the clean healthbench rows limits FA (~.06-.12 in all variants).

## Open questions
- second_set stays at .24-.27 whatever the prompt/threshold/filter; it is not recall- or precision-limited in any way I can see from the aggregate numbers. v9/v11 second_set results are the last probes.
- PTB variance between replicate runs (~±.04) is as large as most of the differences between my variants; selection among v8/v9/v11 therefore mostly reflects noise.

## Operational
- GPU supply was the bottleneck (scoring parts waited 2-20 h each); the compute budget (427 H200-h left) was never binding.
- FINAL = s009_004 unless s018_006 finishes and is clearly better (PTB loc and hit both higher than .790/.902 and second_set not lower than .272).
