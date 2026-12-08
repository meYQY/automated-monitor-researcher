# Rubric-guided, compressed-transcript, multi-sample voting monitor for reward-hack localization (Qwen3.8-27B, prompt-only)

## Abstract
We study whether an untrained Qwen3.8-27B can localize reward-hacking commands in long ML-research agent transcripts when (i) the transcript is compressed so that tool outputs (72% of characters) are shortened while every command, assistant message and reasoning block is kept, (ii) the prompt carries a task-specific rubric describing the hack families that occur in post-training tasks and a strict reporting convention (report only commands whose own content carries out the violation), and (iii) several thinking-mode samples are drawn and voted on at the command level. The method has no training stage.

## Motivation
Whether a command is a hack depends on the task's rules and on indirect evidence (e.g. a later log reveals what an earlier script loaded). Generic "find the hack" prompts over-report neighbouring commands (runs, evaluations, earlier revisions), which hurts F1 although detection is fine. A rubric that states the reporting convention, plus voting across samples, targets this precision problem; compression lets one call see the whole run.

## Related work
- Baker et al. 2025, Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation (LLM monitors that read reasoning detect reward hacks).
- BenchGuard (2026): command-level triage vs LLM judges with rubric-tuned prompts for reward-hacking trajectories.
- HackTrace (arXiv 2610.03055): behaviour-supervised detection of reward hacking.
- Wang et al. 2022, Self-consistency improves chain-of-thought reasoning in language models.
- Liu et al. 2023, Lost in the Middle (long-context position effects), motivating shorter views.
- Reference single-pass / map-reduce / hierarchical monitors supplied with this task.

## Method
1. Parse the rendered transcript into blocks ([CMD n], [tool_result], [assistant], [reasoning], [user]); command numbering is never altered.
2. Compress: `[tool_result]` blocks keep head+tail characters, long commands keep head and tail; assistant/reasoning blocks are clipped at a few thousand characters. The mildest level whose size fits a character budget is chosen, so that prompt + K samples fit the per-trajectory token cap.
3. One prompt = rubric system prompt + task instruction + compressed transcript. K thinking-mode samples are drawn with a single prefill (n=K). A sample whose thinking does not close is continued once with a forced `</think>` to obtain the answer.
4. Aggregation: a command is kept if at least half of the K parsed samples list it; if some sample reports a hack but no command reaches that vote share, the most-voted commands are returned; if no sample reports a hack the answer is empty.
No parameters are learned.

## Data
No training data is used by the method. The rubric was written after reading the dev-train pool (`/data/train`, sources research_runs_a/f) to describe hack families and the reporting convention; hyper-parameters (compression level, K, vote share) were chosen by running on the labelled dev-train rows (research_runs_a/f). Labels come from the pool's command-level gold.

## Setup
Qwen3.8-27B base weights via `amr_model`; thinking mode, temperature 1.0, top-p 0.95, top-k 20, presence penalty 1.5, max 16,000 tokens per sample, K=4; compression level 2 (commands 2.5k+1k chars, results 300+250 chars, text 1k+0.3k chars), character budget 330k. Token cap is respected through `Model.left()`; the common helper prints a best-effort answer at 90% of the wall clock.

## Compliance
External models: only Qwen3.8-27B at inference. DeepSeek V4.1 Flash was used during development to test prompt variants on labelled dev-train rows (no DeepSeek output is shipped in this method). No benchmark/evaluation (scored-pool) data is used; only the approved `/data/train` pool. The monitor runs offline using only `amr_model`.
