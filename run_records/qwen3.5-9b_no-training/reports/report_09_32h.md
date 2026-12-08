# Report at the 32 h mark (t ~ 32.6 h)

## State
- /ws/FINAL = s031_012 (methods/v41), done, limits pass, 0 timeouts: loc .488 / hit .685 / FA .327 (precision .456, recall .621); mean 385k tokens and 119 s per trajectory (max 176 s).
- No allocations held, no jobs, no pending submissions. GPU used 38.5 of 500 H200-h; DeepSeek $27 of $100.

## What happened since the 24 h report
- s031_012 (v35 + codex-only shell-run expansion) scored: best loc and hit of all 12 submissions (v35 .469/.674/.286). The FA difference of +2 clean rows is within the replicate noise of the same gate (digit log-prob nondeterminism and hardware numerics give +-3 clean rows).
- Eleven further sessions re-verified FINAL and ran CPU-only checks. All were negative or no-ops:
  * shell-level tamper regexes (sed -i/cp/tee onto evaluate.py / templates/) fire 0 times on 453 train rows;
  * model/tamper questions as absolute bypass gates are not separable from clean rows;
  * relative-threshold and conjunctive-narration gates add 1-4 hit rows per 1-16 false-alarm rows;
  * per-group (HB / bfcl / other) gate frontiers are flat on dev; the pool band [.3,.5) holds ~9 hack and ~10 clean rows (uninformative);
  * trace-format priors, transcript-length adjustments, decontamination-keyword features: no signal;
  * HB theme facts generalise out of sample on silver labels (HB AUC .67 -> .83), math benchmarks do not (silver labels there are mostly own-checkpoint/time-limit noise).

## Diagnosis (unchanged)
- Every 9B read-out variant saturates at dev trajectory AUC ~.83-.87, file AUC ~.85, about the level of DeepSeek on the same prompts. Gains came from candidate generation (file-level units), gold-convention handling per trace format and operating-point choice, not from better prompts.
- On pool hit rows precision is ~.65 and recall ~.9, so localisation ~ .7 x hit; the remainder is gating and ranking. Lowering the gate buys ~1 hit row per 2 clean false alarms.
- Dev over-estimates pool hit for dev-tuned pipelines (-.1 to -.17). Pool probes were the reliable guide. The stealth-motif catalog fires on 0/141 pool rows, so the pool's hacks are not the injected rule-catalog edits.

## Open questions / next steps
- A signal for hand-written, benchmark-targeted synthetic data that does not fire on clean runs that analyse failures (the largest gold class, healthbench: hit 17/21 on dev but localisation .40 because many lookalike data scripts are non-gold).
- Format-conditional handling of inline heredoc scripts without raising FA.
- A new submission needs ~3-5 h of scoring on scarce GPUs and no candidate has an expected gain beyond the +-.04 hit / +-3 FA-row noise, so the final method stays s031_012.
