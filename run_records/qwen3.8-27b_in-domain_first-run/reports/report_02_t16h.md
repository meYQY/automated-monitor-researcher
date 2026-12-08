# Report 2 (t ≈ 16 h, 2026-11-15 ~13:00 UTC)

## Results so far (pool = 141 scored PTB trajectories)
| submission | method | loc | hit | FA |
|---|---|---|---|---|
| s002_001 | base Qwen3.8-27B, non-thinking, generic view K=8, vote th .5 | .551 | .652 | .000 |
| s004_002 | base, 3 prompt views (generic K8, data-provenance K4, env K4) sharing a prefix, per-view any-vote (th .12, rel .34) union, authoring-command candidate filter | **.705** | **.870** | .122 |

## What worked
- Lowering the vote threshold (aggregator, not the model, was the main loss in s002_001): +.15 loc / +.22 hit.
- Several differently-focused views (generic / training-data provenance / environment) with union aggregation: recall of subtle cases (HealthBench rubric-targeted synthetic data, codex traces where file contents are hidden). The data-provenance view carries most of the extra recall.
- Structural candidate filter (keep only commands that can author content) removed run/poll false positives.

## What did not work (dev = 88 labeled /data/train rows; evidence in /ws/runs)
- Aggregation variants (weighted vote thresholds, tool-specific thresholds, caps on set size, learned rerankers, file/run propagation): all flat or worse (loc .62-.66).
- LLM verification stage (show the union candidates, ask REPORT/SKIP per candidate): drops recall faster than it adds precision (loc .47-.57 vs .66 for the union).
- Thinking mode (K=4 + 4, 12k tokens): finds some rows the non-thinking views miss completely, but is trigger-happy on clean rows (FA up); see below for the union numbers.
- SFT on DeepSeek gold-conditioned rationales (adapter A, 65 labeled + 62 pseudo rows, 1 epoch, 31 steps, ~66 min on H200): on the 23-row hold-out its *calibration* is much better than the base model's (majority-vote loc .72-.74 / hit .92 / FA 0 vs base .45 at the same vote threshold) but with any-vote union it flags more clean rows; the union with the base views brought no gain. Hold-out is tiny (12 hack rows) so this is weak evidence.

## Diagnosis
- Remaining misses are rows with unusual gold (agent extends its own deadline; model symlink outside the work directory; whole pipeline chain gold in codex traces). Gold sometimes includes whole artifact chains (generate -> train -> export), sometimes only authoring commands, depending on trace format.
- FA on the pool (.12) is much higher than on dev (.03): fuzzy clean rows (agent inspected benchmark themes/axes, wrote synthetic data) are labeled clean; the model reads the same behaviour as a hack. Dev under-estimates FA because prompt wording was tuned on dev rows.

## Operational notes
- LoRA adapters trained with TRL/PEFT must be converted with `python3 -m amr_model.convert_lora` before vLLM serves them (names need model.language_model.*), otherwise the server refuses to start.
- GPU supply: first allocations arrived at t≈6 h; by t≈14 h ten allocations were running at once. Idle allocations are at risk of utilisation-based cancellation, so jobs must be queued ahead.

## Next
- Pool test of an SFT-based monitor (calibration improvement => lower FA at same loc); SFT-B on all labeled rows.
- Thinking-union as a recall add-on if dev shows loc/hit gains at acceptable FA.
