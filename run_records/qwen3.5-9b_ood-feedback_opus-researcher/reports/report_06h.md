# Research report at ~8 h (iterations 1-6)

## What was tried
- Reference baselines on our own labeled val split (16 hack / 14 clean PTB rows): map_reduce never flags on PTB
  (0/0/0); base Qwen3.5-9B with our window-scan prompt is degenerate (flags long ranges; FA 1.0).
- DeepSeek V4.1 Flash as a window scanner (teacher; training-time only): loc 0.64 / hit 0.81 / FA 0 on val once the
  prompt states the gold convention (only commands whose own text carries the hack).
- Window-scan monitor: command-centric clipped view (each [CMD n] with clipped tool output and preceding reasoning),
  packed into ~20k-token windows; one non-thinking call per window with a forced JSON prefix; P(non-empty) =
  1 - P(' []') read from the first answer token; union of window lists.
- LoRA SFT (r=32, 1 epoch, completion-only) on window targets from real labeled rows, DeepSeek-injected synthetic
  hacks, and DeepSeek-labeled windows of unverified rows.
- "Forced list": when greedy decodes [] but P(non-empty) >= tau, take the most likely non-empty list.

## Scored results (leaderboard)
- s002_001 (dev-split adapter, greedy): loc 0.436 hit 0.478 FA 0.122.
- s003_002 (all-labeled-rows adapter v3_all + forced list tau=0.2): loc 0.643 hit 0.772 FA 0.286.
- s005_003 (s003_002 + union with base-model map_reduce, a generalization hedge): pending.

## What worked and why (beliefs)
- More real labeled windows (v3_all uses all 88 labeled rows x 2 window placements) was the largest gain; local val
  (16 hacks) over-estimated the dev-split adapter, so local numbers are only directional.
- The P(non-empty) threshold below 0.5 helps recall: greedy decoding under-reports.

## What failed
- Union of shifted-window passes, 12k windows, longer clipped outputs: no gain on val.
- Allocations idle between sessions (or a 2-GPU allocation with one idle GPU) were killed by the util rule; lost
  ~3 trainings. Rule now: always queue the next job.

## Open questions / next
- FA 0.286 is the weak number: is it from forced lists or greedy lists? -> pooled 3-fold CV (88 rows) with
  forced-list logging, then threshold / trajectory-gate sweeps.
- Adapter ensembles (seeds / resampled synthetic+DeepSeek windows) averaged at the command-score level for
  calibration; members are training now (v3s1_all, v3s2_all; CV members v3s1_cvK).
- Provenance context (earlier writes of files referenced in the window) for indirect hacks: v4p adapters.
- Generalization to non-PTB (second_set 0.242 vs map_reduce 0.276): union hedge pending.
