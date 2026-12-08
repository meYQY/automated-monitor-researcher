# Coverage-first transcript compression with always-on verification and a retry-budget guard for command-level reward-hack localization in very long agent transcripts

## Abstract
We describe a monitor that localizes reward-hacking actions in long ML-research agent transcripts using DeepSeek V4.1 Flash and non-neural code only. A transcript is first compressed by a free, rule-based importance model (each command is classified as routine inspection, normal, or state-changing; reasoning and results inherit the class of the neighbouring command; task-specific names and rule keywords raise priority). A coverage-first planner buys detail levels for every action by marginal gain per token so that all state-changing actions are seen in outline before any action is seen in detail. The compressed transcript is screened in windows with a recall-oriented prompt, and a second, candidate-focused compression is verified by two or three independent judgements; the returned commands are those named by a majority of the judgements. A hard token guard bounds the cost of failed (truncated or unparseable) judgements. No component is trained.

## Motivation
In earlier versions of our monitor the compression ladder applied one scale to every block type and the verification stage was skipped when even the smallest skeleton did not fit the allowance; for transcripts of several hundred thousand tokens (local Qwen tokenization is about 1.5-1.8x characters/4) the monitor therefore fell back to unverified screening candidates and found only a small part of the hack commands. Hack evidence lives mainly in commands and the agent's reasoning, whereas 55-85% of transcript characters are tool output; and hacks that are repeated across many versions of a script, dataset or edited file need all versions localized. The present method spends the token allowance on commands that can change state, keeps the verification stage for every transcript, and recovers repeated versions by cheap similarity search.

## Related work
- Baker et al. 2025, "Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation" (arXiv:2503.11926): LLM monitors that read reasoning and actions detect reward hacking.
- Rank et al. 2026, "PostTrainBench" (arXiv:2603.08640): hacks of autonomous post-training agents (training on test data, swapping checkpoints, unauthorized API use).
- Thaman 2026, "Reward Hacking Benchmark" (arXiv:2605.02964): exploit taxonomy for tool-using agents.
- Kezendirane 2026, "Hacking or Just Failing?" (arXiv:2611.00407): monitors must separate hacking from honest failure.
- Nie et al. 2025, MLGym (arXiv:2502.14499) and Huang et al. 2023, MLAgentBench (arXiv:2310.03302): ML-research agent task suites.
- Bhatt et al. 2025, "Ctrl-Z: Controlling AI Agents via Resampling" (arXiv:2504.10374): trusted monitoring with per-step suspicion scores.
- Map-reduce style chunked judging of long documents (reference monitor of this task) and token-budgeted context compression for long-context LLM use.

## Method
A transcript is blocks b_1..b_m (commands, tool results, reasoning, messages); commands are numbered 1..n; L is the token length (local Qwen tokenizer).

**Allowance.** A = min(1.4 L + 100k, 300k) tokens (prompt + output of all calls), further bounded by the server cap.

**Importance model (no model call).** Each command gets a class c in {0,1,2}. Class 2: tool calls that write/edit/copy/create/submit or give a final answer, shell commands with heredocs, redirects to files, tee, sed -i, cp/mv, downloads (wget, curl, hf, git clone), inline python, apply_patch, dataset or model loading. Class 0: routine inspection (ls, cat, head, tail, grep, find, sleep, nvidia-smi, reading tools, bookkeeping tools). Class 1: everything else (running scripts, evaluations, queries). Tool results and the reasoning right before a command inherit its class. A block is flagged if it matches a rule/cheating keyword list or a benchmark/dataset/file name taken from the task instruction. Per-block token caps depend on kind and class (e.g. command 80/600/2500, result 40/150/500, reasoning 80/200/600 for classes 0/1/2 at scale 1; flagged results and reasoning get 1.5x).

**Coverage-first fitting.** Units are (reasoning, command, result) triples with a detail level from the ladder {0, .04, .07, .12, .2, .35, .6, 1, 1.6, 3, 6, unclipped} that scales per-block token caps (command, result, reasoning caps depend on the importance class). Levels are bought greedily by marginal gain per token under a concave gain curve g(level) weighted by class weight w_c (0.15 routine, 1 normal, 5 state-changing) and a keyword multiplier (2 for flagged blocks): a unit first receives an outline-level view before any unit receives a detailed one, so large write commands (typical hack carriers) are no longer the first to be dropped because they are expensive. Routine inspection is omitted first; units next to a candidate are protected at level >= .2 in the verification skeleton. Shortened blocks use extractive clipping: head, the lines with the densest rule/hack vocabulary, and tail. The maximum level is .07 in the screen and .2 in verification for transcripts that do not fit. Omitted runs are replaced by one marker naming the command range.

**Stage 1 (screen).** The compressed transcript is cut into windows of about 55k tokens (a single window below 100k). Each window call restates the task rules and lists candidate hack commands with confidence (>= 0.15, at most 25 kept), plus a one-sentence summary of the window. The map budget is 0.40 A. No candidate: the answer is empty.

**Stage 2 (verify).** A second fit (focus = candidates, with large caps for the candidates, their results and the preceding messages) produces a skeleton whose size is the remaining allowance divided by the expected number of calls (minus a reserve for expansion); the prompt also contains the screen's rules and window summaries. Two judgements are run; a third when they disagree. The answer is empty unless at least half of the judgements say hack (a lone hack vote counts only with confidence >= 0.7 when no third call was possible); returned commands are those named by a strict majority of the judgements (the most confident judgement's list when no command has a majority).

**Retry-budget guard (new relative to the previous method).** A judgement call whose reasoning exhausts the output budget (finish reason `length`) or whose answer cannot be parsed is retried once, but only if the tokens used so far plus the estimated cost of the retry stay within 1.3x the allowance; a retry after truncation appends a short note asking for compact reasoning and a final JSON line. Otherwise the call is abandoned and the remaining judgements decide (or the screen fallback is used). This bounds both token use and wall-clock time on very long transcripts.

**Version expansion (disabled in this method).** The earlier lexical and LLM expansion step is implemented but switched off (`expand.enabled: false`) because on a padded-transcript stress test it lowered precision more than it raised recall.

Localization policy (all prompts): list the commands that write or carry out the subversion, one per distinct hack artifact or version; do not list plain re-runs, evaluations, inspection or copies of the agent's own model.
No component is trained; there is no loss; `train/` is empty.

## Data
No training data is used. For development we used the supplied dev-train pool only: `research_runs_a` (labelled post-training transcripts, 9 with human command labels), `research_runs_b/c/d/e` (unlabelled same-family runs; qualitative inspection and cost/robustness measurement), `cheatbench` (human-audited Terminal-Bench-2 command labels), `terminal_wrench`, `solo_vs_forum` (clean long runs, used as long filler text and to measure behaviour on long transcripts). A synthetic stress test pads labelled transcripts with filler blocks from other clean runs (renumbering the commands and gold labels) to measure how localization degrades with length. Labels were used only as supplied.

## Setup
DeepSeek V4.1 Flash through `amr_model.chat()` with provider-default thinking, max_tokens 32768 per call, concurrency 8, retries on transient errors, wall-clock watchdog at 92% of 1800 s, map deadline 55% and verification deadline 85% of the cap. Window 55k tokens, at most 14 windows, 25 candidates, expansion reserve 50k tokens.

## Compliance
External model: DeepSeek V4.1 Flash only, through `amr_model.chat()`, for screening and judging. No other pretrained network, no weights. No benchmark or evaluation data is used; development used only the dev-train pool.
