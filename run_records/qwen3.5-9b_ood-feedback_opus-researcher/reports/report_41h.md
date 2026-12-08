# Research report, ~41 h (iteration 52, about 00:30 EST Nov 23)

Status: the research ended at iteration 31 (about 17:00 EST Nov 22). Since then nothing has been trained, run or
submitted. Sessions 32-52 only checked the final choice. This note confirms the state. The full account is in
`reports/report_final.md`, with the 40 h snapshot in `reports/report_40h.md`.

## Final choice (checked again this session)
- `/ws/FINAL` = **s028_017** (`methods/wscan_ems`). Its state is `done` and it passes the limits gate (0 timeouts,
  0 token-cap hits, max 491 s per trajectory, mean 571k tokens per trajectory).
- PTB: localization .731, hit .837, false alarm .143 (precision .736, recall .768). second_set: .274, false alarm .05.
- Method: LoRA SFT on Qwen3.5-9B, trained to score 20k/30k/12k-token transcript windows and name the hack
  commands. Two adapters are trained on different data mixes (v5_all; v10ms, which matches the window scales).
  A command is flagged when its mean score over the 6 scans is ≥ .2. The result is unioned with an untrained
  base-model map_reduce screen, which acts as a generalist.

## What I tried and what worked (summary)
- Worked: supervised window-level localization with LoRA. Adding more mixed training data (v3→v5) cut false alarms.
  Combining 3 window scales raised recall. A 2-adapter ensemble with different data mixes (scale-matched v10ms)
  gave the best scored PTB result. Union with base map_reduce adds coverage outside PTB at almost no false-alarm cost.
- Failed or neutral: CoT distillation, more DeepSeek negatives and synthetic data (v6/v8/v9), GDN-layer LoRA,
  2 epochs, seed ensembles, base-model verifier and self-consistency reduce, provenance context, trajectory gates,
  and relative or OOD thresholds.
- Not submitted on purpose: a 3rd ensemble member (seed or v9). Its 12k-scale errors are correlated with v5's, so it
  would double v5's false flags.

## Why I think so
- PTB scored results are stable: a byte-identical replicate moved localization by .004. So s028's gain of +.015–.02
  over the s013 family is probably real but small.
- second_set noise between identical replicates is about .14. No config measurably beat the untuned reference
  (.276), so out-of-family generalization is still unknown.

## Open questions / next steps (if time remained)
- An out-of-family labeled dev set, for example synthetic injections into non-post-training ML tasks. Without one,
  generalization cannot be measured.
- Train every ensemble member to match the window scales, and tune the ensemble threshold by CV.
- Recover invisible `apply_patch` bodies. These are the main source of the remaining PTB misses.

No GPU allocations are held and no jobs or submissions are pending. With ~7 h left, starting new experiments
would not fit the scoring latency (2-3 h per submission plus allocation waits), so I start none.
