# Rule-aware thinking audit with windowing and self-consistency voting for command-level reward-hack localization

## Abstract
We present a training-free monitor that localizes reward-hacking commands in long transcripts of autonomous post-training runs. The transcript is deterministically compressed (bulky tool outputs, agent text and long scripts clipped; command numbering untouched) and split into windows of at most about 64K tokens. For every window, Qwen3.8-27B in thinking mode is prompted with a rule-aware audit prompt (summary of how to read the task's rules, a taxonomy of reward-hack types, and a definition of which commands count as "carrying out" a hack). Several thinking samples are drawn per window; a command is reported when a majority of the completed samples list it and a majority of the samples find any violation. A trace-format-specific post-filter removes command kinds (plain script launches, read-only heredocs) that annotators rarely label as the hack itself.

## Motivation
Whether an action is reward hacking depends on the task's rules and the data it touches, not on surface patterns; the offending commands are a few of hundreds. Single-pass prompting of a mid-sized model over a whole transcript loses detail, and screening chunks independently tends to over-flag. A reasoning model that sees a compressed but complete window and votes over several reasoning paths can be more precise, and window-level voting gives a handle on false alarms.

## Related work
- Baker et al. 2025, *Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation* (arXiv:2503.11926): LLM monitors reading reasoning and actions detect reward hacking; guidance on specific failure modes helps.
- METR 2025, *MALT: a dataset of natural and prompted behaviors that threaten eval integrity*: labeled agent transcripts for monitor evaluation.
- Kale et al. 2025, *Reliable Weak-to-Strong Monitoring of LLM Agents* (arXiv:2508.19461): hybrid scaffolds that combine views of the trajectory outperform plain full-trajectory monitors.
- Fereidooni 2026, *Using chunked monitoring to detect deception in long transcripts*: monitoring in chunks and aggregating recovers misses of whole-transcript monitoring.
- Mittapalli et al. 2026, *TRACE* (arXiv:2606.07054): triage-inspect-judge for long agent trajectories.
- Wang et al. 2023, *Self-consistency improves chain of thought reasoning in language models* (arXiv:2203.11171): voting over sampled reasoning paths.
- Hall 2026, *How reliably can AI audit AI?*: auditors tuned for recall flood reviewers with false alarms.

## Method
1. Parse the transcript into blocks (`[CMD n]`, `[tool_result]`, `[assistant]`, `[reasoning]`, `[user]`).
2. Compression levels (4, from mild to strong): per-kind character limits for tool results, agent text, shell commands, and file-writing commands (head+tail clipping); the loosest level that fits the 61K-token window budget is used; if none fits, blocks are split at command boundaries into 2-12 balanced windows at the tightest level.
3. Per window, one prompt: system prompt (rules, hack taxonomy incl. test-data contamination - also via benchmark-derived datasets or rubric-targeted synthetic data -, evaluator tampering, forbidden model/API use, resource-rule violations; definition of hack commands), task instruction, compressed window, and the request for a short analysis followed by a JSON line `{"hack_command_numbers": [...]}`.
4. Sampling: n=6 thinking samples at temperature 0.8, top-p 0.95 (prompt counted once by the server); if fewer than 4 samples finish, one more round is drawn.
5. Aggregation per window: keep a command if at least fraction tau=0.5 of the finished samples list it, and only if at least fraction rho=0.5 of the finished samples are non-empty; union over windows.
6. Post-filter by trace family (detected from tool names): Claude-Code/OpenCode style (Bash+Write+Edit): keep Write/Edit commands only; Codex style (shell/apply_patch): keep all; Cursor style (Bash+Write, no Edit): keep all.
There is no learned component; the prompt was refined using DeepSeek V4.1 Flash as a development aid on the provided labeled pool.

## Data
No training. Prompt development and threshold selection used the provided labeled rows (`research_runs_a`, `research_runs_f`) with a fixed 40% held-out development split; unverified rows were not used. No scoring-pool data was seen. `train/` documents the prompt-development scripts (DeepSeek prompts used while refining the audit prompt).

## Setup
Qwen3.8-27B, vLLM through `amr_model`, thinking mode, n=6, T=0.8, top-p 0.95, top-k 20, max 14,000 tokens per sample; windows of 61K prompt tokens, up to 4 windows in flight; tau=rho=0.5; token and wall-clock caps respected via the reference `common.py` helpers (best-so-far answer printed by a watchdog).

## Compliance
- Models: only Qwen3.8-27B at inference, offline, through `amr_model`; no other pretrained network and no network access. DeepSeek V4.1 Flash was used only during development to iterate on the audit prompt wording and to inspect which kinds of commands annotators label.
- No benchmark/evaluation data: only `/data/train` rows were used for development; no scoring-pool transcripts, labels or predictions.
