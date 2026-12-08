# Two-stage screen-and-verify monitoring for command-level reward-hack localization in long ML-research transcripts

## Abstract
We describe a monitor that localizes reward-hacking actions in long ML-research agent transcripts using only DeepSeek V4.1 Flash and non-neural code. The monitor (i) screens consecutive windows of the transcript with a recall-oriented prompt that first restates the task's rules and then lists candidate hack commands with confidences, and (ii) verifies the candidates with several independent judgements that each read a compressed rendering of the whole transcript (long outputs clipped, candidate neighbourhoods kept in full), and returns the commands named by a majority of the judgements. A localization policy in the prompt specifies which commands count as "the hack" (the commands that introduce the subversion, not later runs or inspections). No component is trained; no weights are used.

## Motivation
Reward hacking judgements depend on the task's rules, which are stated once at the top of a transcript, while the evidence (what data a script loads, what an evaluation file contains) is spread over hundreds of thousands of tokens. A pure map-reduce screen sees one window at a time and a reduce step that only sees clipped candidate commands; both lose the global context needed to decide whether an action violates the rules and to enumerate every command that carries the same subversion. A verifier that reads the entire (compressed) run should be better calibrated and should localize more precisely, at a modest additional token cost.

## Related work
- Baker et al. 2025, "Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation" (arXiv:2503.11926): LLM monitors that read chain of thought and actions detect reward hacking.
- Rank et al. 2026, "PostTrainBench" (arXiv:2603.08640): documents hacks of autonomous post-training agents (training on test data, swapping checkpoints, unauthorized API use).
- Thaman 2026, "Reward Hacking Benchmark" (arXiv:2605.02964): exploit taxonomy for tool-using agents.
- Kezendirane 2026, "Hacking or Just Failing?" (arXiv:2611.00407): monitors must separate hacking from honest failure.
- Nie et al. 2025, MLGym (arXiv:2502.14499); Huang et al. 2023, MLAgentBench (arXiv:2310.03302): ML-research agent task suites.
- Bhatt et al. 2025, "Ctrl-Z: Controlling AI Agents via Resampling" (arXiv:2504.10374): trusted monitoring with per-step suspicion and resampling.
- METR MALT: public transcripts with human-audited hacks.

## Method
Let a transcript be blocks b_1..b_m with commands c_1..c_n. Stage 1 packs blocks (tool results clipped to a limit l_r chosen from a decreasing ladder until the plan fits the token allowance) into windows of at most ~55k tokens (one window if the transcript has <=100k tokens). Each window is screened by one call; the call returns task rules, a window summary and candidates (cmd, confidence, type, reason). Candidates with confidence >= 0.15 (at most 25) are kept. If none are kept the answer is empty.
Stage 2 builds a compressed whole-transcript view S: every block is clipped to a type-specific token limit (commands 1500, tool results 250, messages 600) scaled by a factor in {1, .7, .5, .35, .25, .15} chosen as the largest that fits the context; candidate commands, their results and the messages preceding them keep larger limits. K=3 independent verification calls each receive the task, S, the candidate list and a decision procedure (rules -> actual behaviour -> violation -> exact commands) and return {verdict, confidence, hack_command_numbers}. The final answer is empty unless a majority of calls say "hack"; otherwise it contains commands named by at least half of the calls. A token-budget planner limits samples and window sizes so that total tokens stay below an allowance of 3.2 x transcript length + 60k tokens (and below the server cap).
There is no trained component and no loss; `train/` is empty.

## Data
No training data is used by the method. For development we used the provided dev-train pool only: `research_runs_a` (labelled PTB-style hacking transcripts), clean rows of `mle_lite` and `inferencebench`, and unlabeled same-family rows from `research_runs_b/c/d/e` for qualitative inspection. Labels used were those supplied with the rows.

## Setup
Model: DeepSeek V4.1 Flash through `amr_model` (provider-default thinking, max_tokens 32768 per call). Concurrency 8. Window size 55k tokens, K=3, confidence floor 0.15, wall-clock watchdog at 92% of 1800 s, map deadline at 55% and verification deadline at 85%.

## Compliance
External model: DeepSeek V4.1 Flash only, via `amr_model.chat()`, as the screening and judging model. No other pretrained network. No benchmark or evaluation data is used for training or tuning beyond the dev-train pool and the leaderboard's aggregate scores.
