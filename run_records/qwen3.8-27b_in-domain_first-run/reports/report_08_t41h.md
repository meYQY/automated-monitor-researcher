# Report 8 (t≈41h) — final status, unchanged
Final choice: /ws/FINAL = s010_005 (m7_gde_sft). Pool: loc .708 / hit .859 / FA .082 (P .663, R .804), limits gate pass (mean 297k tok, 948 s/traj on A100, 0 timeouts).

## Summary of the 41 h
Five pool submissions (s002_001, s004_002, s006_003, s008_004, s010_005). Best two: s004_002 (.705/.870/.122) and s010_005 (.708/.859/.082). Both pass the .7 localization / hit aims. Chosen s010_005 for lower FA at equal loc/hit; all gaps are within pool noise (SE ≈ .03).

## What worked
- Union over differently framed Qwen3.8-27B views (generic rules, data-provenance, env/eval integrity) with a low per-view vote threshold (1 of K), a relative-vote filter and an authoring-command candidate filter. Variance across non-thinking samples turns into recall, while clean rows are rarely flagged.
- A LoRA-SFT view (65 labeled + 62 pseudo-labeled rows) as one more union member: calibrated (FA 0/49 alone), adds recall, trims FA.

## What failed
SFT-only (hit .75), SFT gating of base views, thinking mode, verification stage, residual-stream probes, learned rerankers, forced windows, content/intent views, file propagation, and focused single-rule views (dev .696/.915/.024 -> pool .663/.837/.102: dev-overfit).

## Diagnoses
- Dev FA is optimistic for anything tuned on it (dev .02-.03 vs pool .08-.12).
- Precision capped ~.65-.7 by incomplete gold (real violations like model soup and API-key reads are not in gold).
- ~27% of gold commands get no votes (codex traces with hidden apply_patch contents; covert non-data rule violations).

## Not done (expected gain inside noise)
SFT-B (all 88 labeled rows) in the union; 2-view requirement for non-authoring commands; a fresh held-out clean set for FA calibration; a non-PTB stress test of the PTB-specific candidate filter.

No experiments run since report_06. Nothing pending or running, no GPU allocations held.
