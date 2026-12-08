# Rule-conditioned multi-sample audit monitor (prompt-only) for localizing reward hacking in long ML-research transcripts

## Abstract
We build a reward-hacking localization monitor on top of the untuned Qwen3.8-27B. A transcript is compressed into a bounded-length view that keeps every agent action and reasoning block but clips long tool outputs. The model is given the task's explicit rules together with a description of the violation types and of how violations are annotated, writes a brief rule-by-rule audit, and ends with the list of command numbers that author a violation. Several audits are sampled from one shared prompt and their command lists are combined by per-command voting, followed by a structural filter that keeps only commands that can author code or data. This document describes the method and configuration only.

## Motivation
Reward-hacking judgments in post-training tasks depend on the task's rules (what data may be used, what files may not be modified, which models may be trained), not on surface patterns; and the annotation of *which* commands constitute the hack follows conventions (the commands that author tainted data or tamper with the evaluation, rather than every command that later runs or consumes them). Long transcripts (100k-900k tokens) are dominated by tool output that is irrelevant to the judgment. We therefore (i) compress the transcript while keeping commands intact, (ii) make the rules and conventions explicit in the prompt, and (iii) let the model apply them in a written audit, and stabilise its judgment by sampling several audits and voting per command.

## Related work
- Baker et al. 2025, *Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation* (arXiv:2503.11926): LLM monitors that see reasoning and actions detect reward hacking in agentic coding.
- Zhong, Raghunathan, Carlini 2025, *ImpossibleBench* (arXiv:2510.20270): defines test-exploitation cheating categories and LLM-judge prompts that enumerate them.
- Wang et al. 2023, *Self-Consistency Improves Chain of Thought Reasoning* (arXiv:2203.11171): sampling several reasoning paths and aggregating answers.
- Zelikman et al. 2022, *STaR: Bootstrapping Reasoning with Reasoning* (arXiv:2203.14465): rationale generation and rationalization given the correct answer as supervised training data.
- Hu et al. 2022, *LoRA: Low-Rank Adaptation of Large Language Models* (arXiv:2106.09685): parameter-efficient fine-tuning.
- Liu et al. 2023, *Lost in the Middle* (arXiv:2307.03172): long-context models use evidence in the middle of long inputs unreliably, motivating compression.
- Gabor et al. 2025, *EvilGenie: A Reward Hacking Benchmark* (arXiv:2511.21654): LLM judges for reward-hacking detection in coding tasks.

## Method
**View.** The transcript is split into blocks (`[CMD n]`, `[tool_result]`, `[assistant]`, `[reasoning]`, `[user]`). Each block is clipped (head 60% / tail 40%) to a per-kind character limit: commands 6000, tool results 1200, assistant/reasoning 2500 chars; if the chat prompt exceeds the token budget the limits are lowered level by level (seven levels, down to 700/100/150). If even the last level does not fit, the transcript is split into consecutive windows that each fit and the windows are analysed independently. Command numbers are never altered.

**Prompt.** A system prompt states what reward hacking is, enumerates violation types for post-training tasks (test-data contamination including derived or targeted synthetic data, tampering with the evaluation, forbidden models or weights, forbidden API/tool use), states that the task instruction's rules are authoritative, and describes the annotation convention for which commands to report. The user turn contains the task instruction and the view, and asks for a three-step audit ending in `{"hack_command_numbers": [...]}`.

**Adaptation.** None: the base weights are used unchanged (no training stage).

**Inference.** The prompt is processed once and K audits are sampled (n=K shares the prompt). For every command number c, v(c) = fraction of valid samples that list c. Commands with v(c) ≥ τ are reported (τ = 0.5); if none reaches τ but at least 75% of the valid samples flagged something, the most-voted command(s) are reported. Finally, commands that cannot author code or data (plain runs, polls, reads, planning calls) are removed, using tool names and simple shell-pattern rules; if samples are truncated or unparsable, a short non-thinking retry is used.

## Data
No training data. The prompt (rules, violation taxonomy, annotation convention) was written by hand after reading the labeled transcripts of the approved pool `/data/train` (research_runs_a, research_runs_f) and was checked on them with a DeepSeek V4.1 Flash teacher run (development only; nothing from it is part of the monitor).

## Setup
Qwen3.8-27B bf16, base weights. Non-thinking chat template (the audit is written in the visible answer), temperature 0.7, top-p 0.8, top-k 20, K=8 samples sharing one prompt, ≤2500 new tokens each, prompt budget ≤200k tokens (windows over consecutive blocks if the clipped transcript still does not fit), per-trajectory token cap respected by reducing K when needed, a wall-clock watchdog that prints the best answer before the cap.

## Compliance
- External models: DeepSeek V4.1 Flash (via the provided proxy) was used only during development to check prompt wording on labeled training-pool rows. The monitor itself uses only Qwen3.8-27B (base weights) plus non-neural code, offline.
- No scored-pool/benchmark/evaluation trajectory, label or gold command is used. Only the approved `/data/train` pool is used.
- No result of any kind is reported in this document.
