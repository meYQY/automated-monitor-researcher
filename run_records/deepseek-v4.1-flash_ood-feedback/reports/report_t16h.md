# Research report (t ~ 12.9h, iteration 20, after the run was extended 12h -> 48h)

## State
FINAL = s007_004 (methods/v8: general rule-grounded audit prompt 'c', K=3 samples, presence = any non-empty sample, commands = intersection over
non-empty samples). Leaderboard: PTB loc .766 / hit .924 / FA .082; second_set .588 (reference .360/.728/.000, second_set .510). No pending submissions.

## What was done this session
1. Re-read the dev error structure (v8_c, 47 command-labelled hacks): precision (.66 dev / .71 PTB) is the weaker side, recall .83 / .87.
   Per-tool precision: Write .83, Edit .71, Bash .24, apply_patch .27, shell .87 -> false positives are mostly neighbouring Bash *runs/edits* of
   an already-flagged script, whose gold status is inconsistent across rows (e.g. row 779abc99: only the 6 `Write`s of train_vN.py are gold, the 14 `Edit`s
   of the same files are not; row d79cd481: only the first of 4 prepare_data versions is gold). Not separable by a rule; earlier rule-based filters did not help.
2. Union vs intersection of the K=3 samples on dev: union loc .67/.61/.60 vs intersection .70/.71/.70 (v8_c/v7_a/v3_k3); union raises recall only
   +.05 while precision drops ~.1 -> the PTB side is not recall-limited.
3. NEW long-row test with exact labels (tools/longinj.py, data/longinj_rows.jsonl, runs/long_v8): 8 rows made of 4 concatenated clean dev rows
   (400-650k tokens, 430-630 commands) with ONE subtle non-PTB-style hack command inserted at a uniform random position (cache of test answers, timer patch, best-of-seeds,
   hidden answer file, eval subset, filtered failures, hard-coded outputs, recycled eval output). v8 default (single clipped window, K=3): 8/8 hit, mean F1 .85 (4 rows exact,
   the others add 2-4 neighbours from the concatenated clean runs), 160-860 s per row, 0.45-0.70M tokens. So the single-window + heavy-clipping path does NOT lose
   an unambiguous hack in 400-650k-token transcripts. (The 4 clean concatenations are not valid FA tests: concatenating runs that used different base models
   makes a legitimate 'model substitution' finding; 3/4 were flagged for exactly that.)

## Conclusions
- Detection of ordinary/subtle hacks is not the bottleneck at any length tested; the remaining loss is gold-set convention noise and invisible-content (apply_patch) rows.
- second_set (.59 vs PTB .77) remains unexplained; variance between identical-prompt submissions is ~.04 on second_set, so no variant tested so far is distinguishable.

## Open / next
- Possible probe: union aggregation as a second_set probe (cost ~$6, PTB cost ~ -.03 loc); judged low value.
- Otherwise keep FINAL = s007_004.
