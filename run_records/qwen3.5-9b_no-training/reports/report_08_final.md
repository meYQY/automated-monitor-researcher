# Final report addendum (t ~ 27.5 h)

## Chosen method
- /ws/FINAL = s031_012 = methods/v41: Qwen3.5-9B file-level narrow-question auditor (6 digit-logprob questions per final file content + provenance block, fused with per-step score, trajectory gate .3, file threshold .3, API-client bypass) + codex-only shell-run expansion (apply_patch transcripts: shell runs of flagged files within 4 commands after the write).
- Pool: loc .488 / hit .685 / FA .327 (precision .456, recall .621); 385k tokens, 119 s per trajectory on average, 0 timeouts, limits pass.
- Compared with v35 (same gate, no run-expansion): loc +.019, hit +.011, FA +.041 (2 clean rows). The gate is identical in the two packages, so the FA difference is numerics noise (replicates differ by +-3 clean rows). Chosen because loc and hit, the main goals, are both highest of all submissions and the codex change is motivated by observed gold conventions per trace format (codex gold = apply_patch + shell runs of the hack script).

## Lessons
- Dev (99 rows a+f sources) overstates pool hit for dev-tuned pipelines; pool probes were the only reliable guide. Operating-point probes (tt .6/.5/.4/.3) showed a steep FA/hit trade-off set by non-bfcl benchmarks.
- 9B read-outs saturate around traj AUC .83-.87 irrespective of the prompt variant; improvements come from candidate generation (file-level units), format-specific gold conventions, and operating-point choice.
- Deterministic stealth-motif catalog derived from the dev f-source fires on 0/141 pool rows: generalization from n=1 examples fails.

## If more time
- A better signal for hand-written, benchmark-targeted synthetic data (largest gold class); format-conditional handling of inline heredoc scripts without raising FA.
