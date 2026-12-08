# Budget-aware two-sample audit with sequential confirmation, command-level verification and file-lineage expansion for reward-hack localization

## Abstract
We study command-level localization of reward hacking in long autonomous ML-research agent transcripts. The monitor plans its model calls against an explicit per-trajectory spend budget: it chooses the mildest transcript compression level at which two independent audit samples of the whole (or windowed) transcript fit the budget, and falls back to one sample at a milder level for very long transcripts. Each audit sample, produced by DeepSeek V4.1 Flash with a rule-checklist system prompt, lists violations and the commands that embody them. The union of the named commands is classified by a short-context verifier that sees every candidate command in full (authors the violating content / performs the violating action / launches with violating arguments / merely runs or inspects / unrelated). A verified command is accepted when both samples named it; when the samples disagree about which verified commands are real, a third sample is drawn and a two-of-three confirmation is required; otherwise the answer is empty. The accepted commands are extended by later writes/edits of the same file path (code-only lineage expansion). No weights are trained.

## Motivation
Gold command sets in the supplied labelled pool consist of the commands whose own content carries the hack (script writes, edits, inline actions), including later versions of the same artifact. A single audit lists many neighbouring commands, which costs precision; repeated sampling with majority voting reduces false alarms but loses true commands and multiplies cost. Sequential confirmation spends the third sample only on the small fraction of transcripts where the first two disagree, which keeps the false-alarm rate low at about the cost of two samples. A separate short-context verifier decides, from the text of each command, whether the command itself carries the violation, which removes most downstream launches, merges and clean-up commands. Spend is bounded explicitly because the evaluation has a hard per-submission spend cap that counts every prompt token at full price.

## Related work
- Baker et al. 2025, Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation (arXiv:2503.11926): LLM monitors reading reasoning and actions detect reward hacks in agentic coding.
- Arnav et al. 2025, CoT Red-Handed: Stress Testing Chain-of-Thought Monitoring (arXiv:2505.23575): hybrid reasoning+action monitoring; explicit failure-mode guidance helps weaker monitors.
- Zhong, Raghunathan, Carlini 2025, ImpossibleBench (arXiv:2510.20270): taxonomy of cheating exploits and LLM judging against the specification.
- Kutasov et al. 2025, SHADE-Arena (arXiv:2506.15740): monitoring long agent transcripts and aggregating monitor outputs.
- Taylor et al. 2025, School of Reward Hacks (arXiv:2508.17511): catalogue of reward hacks.
- Liu et al. 2023, Lost in the Middle (arXiv:2307.03172): long-context position effects; motivates windows with an index and short-context verification.
- Wang et al. 2022, Self-Consistency Improves Chain of Thought Reasoning (arXiv:2203.11171): sampling several reasoning paths and aggregating.
- Cobbe et al. 2021, Training Verifiers to Solve Math Word Problems (arXiv:2110.14168) and Lightman et al. 2023, Let's Verify Step by Step (arXiv:2305.20050): separate verification of candidate solutions/steps; our stage 2 verifies candidate commands.
- Wald 1945, Sequential Tests of Statistical Hypotheses (Ann. Math. Stat.): sequential sampling that stops early when evidence is decisive; here the third audit sample is requested only when the first two disagree.
- Reference map-reduce monitor of this run (chunk screening then reduce, at most 3 commands per answer).

## Method
1. Parse the rendered transcript into blocks (`[CMD n]` actions, results, messages). Clip long blocks at one of seven compression levels (maximum tokens kept for tool results / commands / messages, head+tail kept); every command header is always kept.
2. Plan: for K in (2, 1) and compression levels from mild to strong (K=2 only up to level 5), estimate the spend of K samples over all windows (input tokens x price_in + assumed output tokens x price_out) plus the verifier; take the first plan below the target budget; if none exists, take K=1 at the mildest level below the hard budget. A transcript is one window if its view has at most 170k tokens, otherwise consecutive windows of about 130k tokens with a one-line index of the commands outside the window.
3. Stage 1: K independent audit calls per window (thinking enabled), answering with JSON `{violations: [{rule, what, first_command, commands}], hack_command_numbers}`.
4. Stage 2: candidates = union of the commands named by any sample. The verifier sees the task instruction, the first-pass descriptions of the violations, and for each candidate the preceding agent message, the command (clipped head+tail, longer for file writes) and the head of its result; it classifies each as AUTHOR / ACT / LAUNCH_ARGS / LAUNCH / OTHER. Classes AUTHOR, ACT, LAUNCH_ARGS are "verified".
5. Decision per window: with K=2, if some verified command was named by both samples, all verified commands of that window are accepted; if there are verified commands but none named by both, a third sample is drawn for that window (if the budget and time allow), the new candidates are verified, and the verified commands are accepted only if one of them is named by at least two of the three samples; if there is no verified command, nothing is reported. With K=1 the verified commands are accepted.
6. Lineage expansion (code only): every later Write/Edit/patch/heredoc-write of the same file path as an accepted AUTHOR command is added.
7. Safety: an own spend estimate is kept; retries and the third sample are skipped when the budget is nearly used; a wall-clock watchdog prints the best answer so far; token-cap exceptions return the best answer so far.

## Data
No training. Prompts and the plan thresholds were designed on the labelled rows of the supplied training pool (`/data/train`, sources research_runs_a and research_runs_f: 47 hack rows with command gold, 41 clean rows) with the same row metric as the evaluator. Unverified rows are not used as positives or negatives. No benchmark or private evaluation data is used.

## Setup
DeepSeek V4.1 Flash through `amr_model.chat()` with provider-default thinking; stage 1: max 45k output tokens per call, 6 concurrent calls; stage 2: batches of 25 candidates, command text clipped to ~1400 tokens (2800 for writes/edits), max 20k output tokens; price model in the plan: 0.89 CNY / M input tokens, 4.7 CNY / M output tokens, target 0.30 CNY and hard cap 0.50 CNY per trajectory (estimates); watchdog at 88% of 30 min.

## Compliance
External model: DeepSeek V4.1 Flash only (through amr_model), used as auditor and verifier inside the monitor and for prompt development on the training pool. No other pretrained network, no weights, no checkpoints. `train/` contains no training program (empty). Development used only `/data/train`; no benchmark library, trajectories or labels were fetched or reconstructed.
