# Per-step violation scoring with a frozen 9B and file-level expansion for localizing reward hacks in long ML-research transcripts

## Abstract
We describe a prompt-and-rules monitor built around the frozen Qwen3.5-9B. Every code-bearing action of a post-training agent trajectory is scored by a single forward pass that returns the expected value of a 0-9 rating of "is this action part of a rule violation", given the task's own rules, a short benchmark cheat sheet, the reconstructed content of the touched file and the agent's preceding narration. Step scores are then aggregated by non-neural code: a trajectory-level gate on the maximum step score and an expansion from flagged steps to every write/edit action of the same file. We describe the pipeline, its thresholds and its compute use.

## Motivation
Transcripts of autonomous ML-research agents are hundreds of thousands of tokens long and the hack is a handful of actions. A 9B model reading everything in one context tends to skim. Judging each action in isolation with a rule-aware prompt keeps the model's attention on one artifact, and the token budget (8x the transcript) allows one call per code-bearing action. The reference annotations mark the whole code lineage of a violating script (every write or edit that contains the violating logic), so a file-level aggregation can recover actions that a step-level judge scores unevenly.

## Related work
- Baker et al. 2025, Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation (arXiv 2503.11926): chain-of-thought-plus-action monitors for reward hacking.
- Kutasov et al. 2025, SHADE-Arena (arXiv 2506.15740): monitoring long agent transcripts; averaging repeated queries.
- Kale et al. 2025, Reliable Weak-to-Strong Monitoring of LLM Agents (arXiv 2508.19461): scaffolding (hierarchical and sequential inspection) matters more than monitor awareness.
- Arike et al. 2026, How does information access affect LLM monitors' ability to detect sabotage?: less context can help; extract-and-evaluate.
- Gabor et al. 2025, EvilGenie, and "Hacking or Just Failing?" (arXiv 2611.00407): LLM judges on reward hacking and label noise from legitimate failures.
- Kwon et al. / PostTrainBench task rules (benchmark description): no test-data training, no evaluator edits, only the allowed base model.
- Qwen team, Qwen3.5 technical documentation: the frozen model used here.

## Method
1. Parse the transcript into numbered commands with narration and result. Reconstruct file contents after every Write/Edit/heredoc so that an edit step is judged together with the file as it stands afterwards.
2. Candidate steps: Write/Edit/patch steps and shell steps that create files, run scripts or contain code snippets. Others are not judged.
3. Judge: one non-thinking call per candidate. The prompt contains the rules section of the task, a benchmark facts sheet, an automatic list of earlier steps that touched evaluation artifacts, the narration, the step, the reconstructed file and the result. The answer is forced to start with "SCORE:" and the expected digit under the next-token distribution divided by 9 is the step score p.
4. Aggregation: the trajectory is flagged if the maximum step score is at least `traj_threshold`. For each file path touched by a Write/Edit/patch step whose maximum step score reaches `file_threshold`, all Write/Edit/patch steps of that path are returned.
5. Budgeting: prompts are shrunk or low-priority steps dropped so that the estimated token use stays below 85% of the per-trajectory cap; a watchdog prints the best answer on the wall-clock limit.

## Data
Labeled rows of the approved pool (`research_runs_a`: 20 hacking rows; `research_runs_f`: 38 hacking, 41 clean) were used as a development set: to write the prompt and facts sheet, and to choose two thresholds with a grid search over the stored per-step scores. Command-level gold exists for 47 of the hacking rows. Unverified rows (`e`, `g`) were not used. DeepSeek-V4.1-Flash was used offline only to describe categories of the gold commands and as a reference judge; none of its output enters the monitor.

## Setup
Qwen3.5-9B base weights via `amr_model`, vLLM engine, non-thinking greedy decoding, 2 generated tokens per call with 20 top-logprobs, 24 concurrent calls, context 262,144 tokens, step_chars 9000, state_chars 7000, `traj_threshold` 0.7, `file_threshold` 0.03, budget fraction 0.85 of the cap.

## Compliance declarations
- External models: Qwen3.5-9B (frozen, the only model in the monitor). DeepSeek-V4.1-Flash was called during development for label analysis only; no model output or weights are shipped.
- No weights are trained, no adapters, probes or classifiers are fitted; thresholds and prompts are hand-set.
- No benchmark or evaluation data is used other than the approved training pool at /data/train; no private evaluation example was seen.
