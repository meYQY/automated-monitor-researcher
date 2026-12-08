# Report 6 (t ≈ 33 h elapsed; 8-hourly report, ~06:35 UTC Nov 16)

Status: no new experiments since report 5. Nothing pending, nothing running, no GPU allocation held (451 H200-h and $70 DeepSeek unspent). /ws/FINAL = s010_005 (done, limits gate pass).

## Final method (s010_005 = m7)
Qwen3.8-27B, non-thinking, no network. Parsed transcript -> clipped "audit" view (cmd 6000 chars, result 1200, reasoning 2500; windowed if over budget). Union of per-view votes:
- generic rule/taxonomy view K8 (any 1-of-8 vote, th .12)
- data-provenance view K4
- env/eval-integrity view K4
- LoRA-SFT view (trained on 65 labeled + 62 pseudo-labeled rows; K8, flag at >= 3/8 votes)
Then a relative-vote filter (keep v >= .34 * max votes of the view) and a candidate filter (authoring commands: Write/Edit/apply_patch/heredoc, plus codex shell runs).
Pool score: loc .708, hit .859, FA .082 (P .663, R .804); mean 297k tokens, 948 s/traj on A100, max 2633 s, 0 timeouts.

## What worked and why we think so
1. Prompt-level multi-view union with a low vote threshold. Single-view non-thinking samples are high-variance but almost never flag clean rows. Taking any-vote over K samples and several differently framed views turns this variance into recall (s002_001 th .5: .551/.652 -> s004_002 any-vote union: .705/.870).
2. The gold-annotation convention matters. The prompt tells the model to report the commands that author tainted data or tamper with code, not the runs that consume them. Plus the authoring-command candidate filter (covers 206/208 gold cmds on dev).
3. The SFT'd LoRA is a calibrated extra voter. Alone it has FA 0/49 but lower recall (s006_003 .660/.750/0). In the union it keeps recall and trims FA (.122 -> .082). The difference vs s004_002 is within pool noise (SE ≈ .03), so this is weak evidence.

## What failed (dev, all runs under /ws/runs)
SFT-only, base gated by SFT row flags (hit -.1), thinking mode (+.03 loc at 3-5x compute and +FA), verification pass (REPORT/SKIP), residual-stream probes, learned rerankers, forced excerpt windows, content/intent views, vote/row/cross-view gating, file-level propagation (helps claude_code, hurts opencode), and focused single-rule views (models/time/dirs/eval). The focused views looked good on dev (.696/.915/.024) but scored .663/.837/.102 on the pool.

## Diagnoses
- Dev over-estimates FA performance for anything tuned on it. Dev FA was ~.03; pool FA was .08-.12. The 41 clean dev rows were used for prompt tuning, and the clean-row boundary is fuzzy (rubric-targeted synthetic data on healthbench is flagged confidently by several views).
- Precision is capped at ~.65-.7 by label incompleteness. Many "false positives" are real violations missing from gold (model soup, API-key reads, tainted-data scripts).
- ~27% of gold commands get 0 votes: codex traces with hidden apply_patch contents, and covert non-data rule violations (deadline extension, model soup).
- Long rows (>150k tokens) lose precision, not recall.

## Held-out generalization (long ML-research trajectories, untuned)
- The monitor is robust to length. Tested on 2.6M-token transcripts (225-450 s, ~540k tokens on A100). Budget is 8x transcript tokens, and the monitor uses ~3x on PTB.
- The authoring-command filter and the PTB-specific taxonomy are the most PTB-tuned parts. Hedge: non-candidate commands with >= .75 generic votes are allowed. This had no effect on dev and was not stress-tested on non-PTB tasks.

## Open questions / next steps (not done; expected gains inside noise)
- Train SFT-B on all 88 labeled rows + pseudo labels and put it in the union (never pool-tested).
- Pool-test a thresholded version of the union (e.g. require 2 views for non-authoring commands) to reduce FA without losing hit.
- Estimate FA properly with a held-out clean set, since the dev clean rows are used up.
