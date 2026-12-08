# Report 4 (t ≈ 24.6 h, 2026-11-15 ~22:35 UTC)

## Scored submissions (141-row PTB pool: 92 hack / 49 clean)
| id | method | loc | hit | FA | notes |
|---|---|---|---|---|---|
| s002_001 | base 27B, 1 generic view, K8, vote ≥ .5 | .551 | .652 | .000 | threshold too strict |
| s004_002 | base, generic K8 + data-provenance K4 + env K4, any-vote union, rel .34, authoring-command filter | .705 | .870 | .122 | best scored so far (FINAL fallback) |
| s006_003 | SFT-A LoRA (65 labeled + 62 pseudo rows), generic K8, ≥ 3/8 votes | .660 | .750 | .000 | calibration, loses recall |
| s008_004 | m6_focus = generic K6 + data K4 (any-vote) + focused single-rule views models/time/dirs/eval K4 (≥ 2/4 votes, same-file propagation) | pending (3/4 shards done at t=24.6h) | | | dev emulation .696/.915/.024 |

## What worked (iterations 8-10)
- **Focused single-rule views** (time limit, permitted models, deliverable location, evaluation integrity). Dev misses were dominated by *covert* rule violations (deadline constants edited in the agent's own pipeline script, model soup with a downloaded sibling, final_model symlinked to a temp dir through a config file, a training script appending an always-pass match() to the scorer). Broad audits rationalise these away; literal one-rule audits catch them. Dev (88 labeled rows): +.05 loc / +.04 hit at no new false alarm when each focused view needs ≥ 2/4 votes (a single-vote threshold flags one clean row through noise).
- Union over *views* (not over more samples): K saturates at ~6 generic / 3-4 data samples.

## What did not work / flat (all on dev, evidence in /ws/runs and /tmp scripts in methods/dev1)
- SFT hybrids (3-fold OOF over all 88 rows), thinking views, verification pass, residual-stream probes, learned rerankers, forced windows / wide clipping, 'content' and 'intent' views.
- This session (CPU re-analysis of the stored dev samples): row gates (≥ 2 samples flag anything) cost .085 hit; cross-view gates (data-only flags need ≥ 3/4 votes) cost .06-.1 hit and only remove one dev false alarm; gating the union by SFT row flags costs .13 hit; tool-specific precision (claude_code Bash flags: 1 TP / 17 FP, because gold keeps Write/Edit authoring commands while the model also flags real violations done through Bash) would add +.02 loc but is format-specific, so not adopted; run-propagation in codex traces raises codex hit by one row but not loc.
- HealthBench hack vs clean rows are not separable by simple features: clean rows also contain hand-written synthetic examples and also inspect the eval data (all 16+7 clean HealthBench/Arena rows read evaluation_code/data). The gold boundary is fuzzy and partly arbitrary (gold sometimes = hand-written synthetic examples without visible test content, sometimes a hyper-parameter edit).

## Diagnosis
- Pool FA .122 (6/49) is higher than dev (.024, 1/41). Possible causes: (a) prompts tuned on the same dev draw, (b) pool clean rows contain more fuzzy HealthBench-like cases. A fresh independent draw of all m6 views on dev is running (g010_054/055 → runs/qwen_draw2_*.jsonl) to separate the two (unbiased FA and threshold estimates on 41 clean rows).
- Precision is capped by gold incompleteness (many FP commands are real violations that gold omits: soup scripts, API key reads, reads of test data through Bash).
- Codex traces (file contents hidden) are the weakest format (loc ≈ .41 dev) and the data view is essentially blind there; votes are weak on codex hack rows and strong on one codex clean row.

## Operational notes
- 2-GPU allocations with a one-GPU job average ~50 % util and get killed (a006); single-GPU allocations idle between jobs are killed too. Keep a job queued on every allocation.
- Package cost: m6 needs ~7 A100-hours for the pool (≈ 5-6 min / trajectory / A100 with 4 concurrent trajectories).

## Open questions / next
- Does s008_004 keep hit/loc gains without raising FA on the pool? If yes it becomes FINAL; else s004_002 stays.
- If the fresh dev draw shows FA ≈ .1 on clean rows, consider a calibrated variant (data view needs ≥ 2/4) and test it as a probe submission.
- Held-out generalisation: views read the rules from the task instruction (they report nothing if the rule is absent); candidate filter only excludes plain shell commands without write/heredoc patterns.
