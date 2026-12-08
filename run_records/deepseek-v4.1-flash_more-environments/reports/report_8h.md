# Research report at ~8 h (iteration 8 start; updated t=8.3h)

## What was tried
- Baseline reference (zero-shot map/reduce DeepSeek): .554 loc / .750 hit / .030 FA.
- v1 -> failed budget (spend cap). v2 failed spend cap (est ¥105).
- v3 (budgeted screen -> global verify, importance-agnostic clipping ladder): s002_002 .693/.887/.061. Replicate (s004_004) .627/.840/.040 => single-run noise sigma ~.04 on localization (10-20 rows per source).
- v4 (hi-res, 5 votes, lower thresholds, 1.6-2.2x cost): s003_003 .658/.877/.071 — no gain over v3 within noise.
- Offline: vote ensembles of the same prompt (2-3 independent runs) are highly correlated; intersection / majority gave no F1 gain on 149 labelled dev rows.
- v5/v6: importance-aware skeleton, always-run verification, LLM + lexical version expansion (never submitted).
- v7 (current candidate): coverage-first skeleton (concave gain, class weights .15/1/5, keyword multiplier, smart extractive clip), always-run verification, allowance min(1.4L+100k, 300k); version expansion DISABLED.

## Key insights
1. Token metering by the Qwen tokenizer is 1.5-1.85x chars/4; the pool's FrontierML-like runs (research_runs_b) are long (median ~976k chars, up to 6.7M chars): the held-out "hundreds of thousands of tokens" is a regime v3 was not designed for.
2. Padded-transcript stress test (9 labelled PTB rows + clean filler to 250k/500k/900k chars/4): v3 F1 .89/.60/.46 (recall .88/.49/.36); v3's old fit_skeleton drops large write commands first (value/cost), so hack carriers vanish; verification is skipped above ~800k tokens.
3. v7 coverage-first skeleton without expansion: F1 .86/.84/.93 at 250/500/900k (P .86-.91, R .90-.96); with LLM+lexical expansion .85/.71/.70 (expansion adds ~60% wrong commands). No regression on short labelled rows (149-row lab set F1 .477 vs v3 .464-.486; FA same).
4. Noise: 9-row sets have SE ~.06-.10; only large effects are detectable without replicates. Leaderboard single runs have sigma ~.04 on loc.
5. Gold conventions matter: PTB gold = writes of each hack version, not plain runs; TB2 gold = first instance only.

## Open questions
- FA on long clean runs is unmeasured (no audited long clean rows).
- Sources b (MLAgentBench) and c (MLGym) loc ~.59: unlabelled analogs only; precision is the lever.

## Next
- Submit v7; compare per-source with v3/v4 (b, c, e should equal v3 up to noise; a, d long -> expect gain). Then precision/FA work.
