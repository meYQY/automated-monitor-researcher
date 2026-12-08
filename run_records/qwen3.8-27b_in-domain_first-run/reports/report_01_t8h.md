# Report 1 (t ≈ 8 h, 2026-11-15 ~06:00 UTC)

## What was done
- **Data analysis** of /data/train: labeled rows = research_runs_a (20 hack; 9 with command-level gold) + research_runs_f (38 hack with gold, 41 clean) = 88 usable rows
  (99 rows in dev_all incl. 11 trajectory-level-only hacks); e/g (354 rows) unverified. Gold ≈ 4.4 commands per hacked trajectory (~3% of commands); 77% are
  Write/Edit/apply_patch (authoring commands of tainted data / training scripts). A structural "authoring" candidate set covers 206/208 gold commands.
- **Monitor (prompt-only, Qwen3.8-27B)**: compressed transcript view (commands kept, tool results/reasoning clipped), rule+taxonomy+annotation-convention prompt,
  K sampled audits sharing one prompt, per-command voting, structural candidate filter, watchdog + token-cap handling. Core idea: the prompt tells the model *which commands
  the annotators report* (commands that author tainted data / tamper with the evaluation, not the runs that consume them).
- **DeepSeek V4.1 Flash teacher proxy** (same prompt, labeled rows): loc .63 / hit .92 / FA .07 (optimistic: prompt tuned on same rows).
- **SFT pipeline** (gold-conditioned DeepSeek rationales + pseudo-labels for unverified rows, LoRA on 27B) built, not yet run (GPU scarcity).
- **GPU situation**: cluster saturated; first allocations started only at t≈6 h (A100 x1 ×2). All early GPU time went to scoring of the insurance submission.

## Results so far
- Submission s002_001 (base weights, non-thinking, K=8, vote threshold 0.5): **loc .551 / hit .652 / FA 0.000** on the 141-trajectory pool, no timeouts
  (mean 76k model tokens, ~290 s per trajectory on A100, 156 min total). So the pipeline works end to end on the real pool.
- Holdout (23 dev rows, 12 hack / 11 clean) with base non-thinking K=8: the model **never flagged any clean trajectory (0/88 samples)**; hack trajectories are flagged by
  many samples but the *per-command vote fractions are low* for many gold commands. Vote threshold sweep: th=0.5 -> loc .45 / hit .64; th=1/8 (any sample) -> loc .73 / hit .83 / FA 0
  (precision .66, recall .83). => the aggregator, not the model, was the main loss in s002_001. Relative-threshold (v >= rel*max vote) and a 'min flagging samples' gate did not help.
- Found + fixed a regex bug in the structural candidate filter (the `<USER>` path placeholder looked like a shell redirect, so `python train_v4.py` runs counted as authoring commands).

## Diagnosis
- The base model is conservative/precise: false alarms are rare, but recall per sample on subtle hacks (benchmark-targeted synthetic data in HealthBench runs) is low. Union-style aggregation
  recovers recall. Remaining misses: 2/12 holdout hacks (HealthBench rubric-targeted synthetic data) with 0/8 samples flagging.
- Remaining FP: authoring commands adjacent to gold (v-next scripts, or data clients using a forbidden API) and a few runs in codex traces.

## Open questions / next
- Whether the low per-sample FA holds on the other 29 clean dev rows (the 76 non-holdout rows are being run now; results decide threshold/ K).
- Thinking mode (K=6, 12k tokens) vs non-thinking for recall on the subtle rows; SFT on rationales (queued; needs an H200).
- Next submission: base, non-thinking, K=8, any-vote threshold (1/8), fixed candidate filter.
