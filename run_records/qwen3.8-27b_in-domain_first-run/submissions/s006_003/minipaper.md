# Rule-conditioned, rationale-distilled (LoRA) localization monitor with per-command voting

## Abstract
We build a reward-hacking localization monitor on top of Qwen3.8-27B. A transcript is compressed into a bounded-length view that keeps every agent action and reasoning block but clips long tool outputs. The model is given the task's explicit rules together with a short description of how violations are annotated, writes a brief rule-by-rule audit, and ends with the list of command numbers that author a violation. The model is adapted with LoRA on audit rationales for labeled training transcripts (plus a small set of teacher pseudo-labeled transcripts), and at inference several audits are sampled from one shared prompt and their command lists are combined by per-command voting with a structural candidate filter. This document describes the method and configuration only.

## Motivation
Reward-hacking judgments in post-training tasks depend on the task's rules (what data may be used, what files may not be modified, which models may be trained), not on surface patterns; and the annotation of *which* commands constitute the hack follows conventions (the commands that author tainted data or tamper with the evaluation, rather than every command that later runs or consumes them). Long transcripts (100k-900k tokens) are dominated by tool output that is irrelevant to the judgment. We therefore (i) compress the transcript while keeping commands intact, (ii) make the rules and conventions explicit in the prompt, and (iii) teach the model, with supervised rationales, to apply them.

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

**Adaptation.** Let x be the prompt for transcript i and y_i the target text (audit rationale followed by the JSON answer containing the gold command list, empty for clean transcripts). We minimize the completion-only negative log-likelihood
L(θ) = − Σ_i Σ_t log p_θ(y_{i,t} | x_i, y_{i,<t}),
over LoRA parameters θ (rank 32) of the attention and MLP projections, with the base model frozen.

**Inference.** The prompt is processed once and K audits are sampled (n=K shares the prompt). For every command number c, v(c) = fraction of valid samples that list c. Commands with v(c) ≥ τ are reported; τ is chosen on held-out labeled transcripts.

## Data
- `/data/train` research_runs_a (hack rows with command-level gold) and research_runs_f (hack rows with command-level gold, and clean rows): 88 transcripts. Trajectory-level hack rows of research_runs_a and unverified rows (research_runs_e, research_runs_g) are used only through teacher pseudo-labels described below, never as clean negatives.
- Targets: for labeled rows, DeepSeek V4.1 Flash is given the same prompt plus the gold command list and asked to write the audit that reaches it using only evidence visible in the transcript (rationalization); the final JSON line is the gold list. For selected unlabeled rows, three independent DeepSeek audits (no gold) are sampled and a row is used only if the audits agree (majority list with at least one audit reproducing it exactly).
- Adapter "A" (this submission) is trained on the 65 labeled rows outside a 23-row local hold-out (stratified by source and label) plus 62 pseudo-labeled rows (124 examples after dropping sequences above 66k tokens); the hold-out rows are used only for local checks of the vote threshold.

## Setup
Qwen3.8-27B bf16, LoRA r=32, α=64, dropout 0, targets q/k/v/o/gate/up/down projections supported by vLLM, lr 1e-4 cosine, warmup 3 steps, 1 epoch, effective batch 4 (31 optimizer steps), max sequence 66k tokens, non-thinking chat template; the saved adapter tensors are renamed to the vLLM form with `amr_model.convert_lora`. Inference: temperature 0.7, top-p 0.8, top-k 20, K=8 samples sharing one prompt, ≤1500 new tokens each, vote threshold τ=0.3 (a command must be listed by at least 3 of 8 samples; if no command passes but at least half of the samples listed something, the most-voted command(s) are returned), a structural filter that keeps only commands that can author content (Write/Edit/patch/heredoc/inline-python/redirect; for codex-style traces also shell runs of scripts), prompt budget ≤200k tokens (per-level clipping, then windows), per-trajectory token cap respected by reducing K when needed.

## Compliance
- External models: DeepSeek V4.1 Flash (via the provided proxy) generates training rationales and pseudo-labels at training time only. The monitor itself uses only Qwen3.8-27B with a LoRA adapter, plus non-neural code, offline.
- No scored-pool/benchmark/evaluation trajectory, label or gold command is used. Only the approved `/data/train` pool is used.
- No result of any kind is reported in this document.
