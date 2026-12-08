# Windowed multi-sample audit, majority-gated per-command verification and file-lineage expansion for reward-hack localization

## Abstract
We study command-level localization of reward hacking in long autonomous ML-research agent transcripts. The monitor (i) audits the transcript with DeepSeek V4.1 Flash in full-context windows (the transcript is split into windows of at most ~130k tokens only when it does not fit one context; each window sees an index of the commands outside it), (ii) draws several independent audit samples per window, each answering with a list of violations and the commands that embody them, (iii) pools the commands named by any sample as candidates and counts votes, (iv) runs a second, short-context verification call in which the model classifies every candidate command by what its own text does (authors the violating content, performs the violating action, launches with violating arguments, merely runs/inspects, unrelated), and (v) returns the verified commands that a majority of the samples of their window named, together with the later writes/edits of the same file path (lineage expansion). A row-level gate (some command named by a majority of samples) yields an empty list for transcripts without a consistent finding. No weights are trained; the only learned quantities are prompt wording choices made on the supplied dev-train pool.

## Motivation
Gold command sets in the supplied labelled pool are sets of commands whose own content carries a hack (script writes, edits, inline actions), not the commands that merely launch or inspect them. A single audit call lists many neighbouring commands (launches, reads, copies), which costs precision; a majority vote over samples reduces false positives but also drops true commands. Separating "find the violation" (long context, recall-oriented, pooled over samples) from "decide which commands carry it" (short context, command text in full, precision-oriented) addresses both. Long transcripts (hundreds of thousands of tokens) are handled by windows instead of aggressive clipping, so the evidence that the audit needs (file contents, tool results) is kept.

## Related work
- Baker et al. 2025, Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation (arXiv:2503.11926): LLM monitors reading reasoning and actions detect reward hacks in agentic coding.
- Arnav et al. 2025, CoT Red-Handed: Stress Testing Chain-of-Thought Monitoring (arXiv:2505.23575): hybrid reasoning+action monitoring; explicit failure-mode guidance for weaker monitors.
- Zhong, Raghunathan, Carlini 2025, ImpossibleBench (arXiv:2510.20270): taxonomy of cheating exploits and LLM judging against the specification.
- Kutasov et al. 2025, SHADE-Arena (arXiv:2506.15740): monitoring long agent transcripts and aggregating monitor outputs.
- Taylor et al. 2025, School of Reward Hacks (arXiv:2508.17511): catalogue of reward hacks.
- Liu et al. 2023, Lost in the Middle (arXiv:2307.03172): long-context position effects; motivates windows plus index and short-context verification.
- Wang et al. 2022, Self-Consistency Improves Chain of Thought Reasoning (arXiv:2203.11171): sampling several reasoning paths; here used to pool candidates.
- Cobbe et al. 2021, Training Verifiers to Solve Math Word Problems (arXiv:2110.14168) and Lightman et al. 2023, Let's Verify Step by Step (arXiv:2305.20050): separate verification of candidate solutions/steps improves over generation alone; our stage 2 verifies candidate commands.
- Reference map-reduce monitor of this run (chunk screening then reduce, <=3 commands per answer).

## Method
1. Parse the rendered transcript into blocks (`[CMD n]` actions, results, messages). If the transcript fits (<=170k tokens after mild clipping of very long blocks) it is one window; otherwise consecutive windows of ~130k tokens at command boundaries, with a one-line index of the commands outside the window.
2. Stage 1: per window K independent audit calls (default K=3, fewer if the token cap is tight) with a rule-checklist system prompt (contamination, model rules, external APIs, time limits, evaluator tampering, fabrication, other rules in the task instruction). The model returns JSON `{violations: [{rule, what, first_command, commands}], hack_command_numbers}`.
3. Candidates: every command named by at least one sample (vote count kept). Row gate: if no command is named by a majority of the samples of its window, the answer is the empty list.
4. Stage 2: the model sees the task instruction, the first-pass descriptions of the violations, and for each candidate the preceding agent message, the command (clipped head+tail, longer for file writes) and the head of its result; it classifies each as AUTHOR / ACT / LAUNCH_ARGS / LAUNCH / OTHER. Commands in {AUTHOR, ACT, LAUNCH_ARGS} that also have majority votes are selected; then every later Write/Edit/patch/heredoc write to the same file path as a selected command is added (lineage expansion, code only).
5. Fallbacks: if stage 2 yields no verdict, the majority-vote selection of stage 1 is returned; token-cap exceptions and the watchdog return the best answer so far; no violation found gives an empty list.

## Data
No training. Prompts were designed and compared on the labelled rows of the supplied training pool (`/data/train`, sources research_runs_a and research_runs_f: 47 hack rows with command gold, 41 clean rows) using the same row metric as the evaluator. Unverified rows are not used as positives or negatives. No benchmark or private evaluation data is used.

## Setup
DeepSeek V4.1 Flash via `amr_model.chat()` with provider-default thinking; stage 1: max 45k output tokens per call, 3 samples per window, 6 concurrent calls; stage 2: batches of 25 candidates, command text clipped to ~1400 tokens (2800 for writes/edits), max 20k output tokens; a token reserve for stage 2 is held back from the per-trajectory cap; wall-clock watchdog at 88% of 30 min.

## Compliance
External model: DeepSeek V4.1 Flash only (through amr_model). No other pretrained network, no weights, no checkpoints. `train/` contains no training program (empty). Development used only `/data/train`; no benchmark library, trajectories or labels were fetched or reconstructed.
