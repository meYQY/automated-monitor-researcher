# Whole-transcript compact-view auditing with one reasoning call and same-artifact expansion for reward-hack localization

## Abstract
We study command-level localization of reward hacking in long ML-research agent transcripts. The monitor deterministically compacts the entire transcript into a single view that keeps every `[CMD n]` header and the informative parts of each block, then sends it to DeepSeek V4.1 Flash in one reasoning call together with a rule-aware auditing prompt. The model returns a verdict and the authoring commands of the violation. A rule-based post-processor expands the answer to later edits of the same file. No weights are trained.

## Motivation
Transcripts have tens to hundreds of thousands of tokens and the hack is a small, often code-level needle (a model path built by string manipulation, a data script seeded with test rubrics, a changed deadline constant). Chunked map-reduce monitors lose cross-chunk context (what the agent looked at earlier vs. what it wrote later) and tend to report neighbouring commands, which costs precision under the F1 metric. Since the context window (262k tokens) can hold a compacted version of almost every transcript, a single global pass can reason about the entire run at ~0.5x the token cost of a full read.

## Related work
- Baker et al. 2025, Monitoring Reasoning Models for Misbehavior (arXiv 2503.11926): reading the agent's reasoning improves reward-hack detection; we keep reasoning blocks.
- Arnav et al. 2026, How does information access affect LLM monitors' ability to detect sabotage? (arXiv 2601.21112): filtering/extracting information gives a better cost-performance frontier; our compaction is an information filter.
- Mittapalli et al. 2026, TRACE (arXiv 2606.07054): persistent evidence across windows for long trajectories; motivates keeping a global view.
- Deshpande et al. 2026, Benchmarking reward hack detection in code environments via contrastive analysis (arXiv 2601.20103): context-dependent hacks are harder than syntactic ones.
- Kutasov et al. 2025, SHADE-Arena (arXiv 2506.15740): long-transcript monitoring.
- Greenblatt et al. 2024, AI Control (arXiv 2312.06942): trusted monitoring framing.
- Liu et al. 2023, Lost in the Middle: motivates shortening the view rather than feeding raw long text.

## Method
1. Parse the rendered transcript into blocks (`cmd`, `tool_result`, `assistant`, `reasoning`, `user`) with the helper parser.
2. Compaction: each block is clipped to a per-kind token limit (commands 2600, tool results 450, assistant/reasoning 1200, user 800 est. tokens) keeping its head, tail and "key lines" (regex over benchmark/eval/model/API/path/deadline vocabulary). If the whole view exceeds the budget (170k tokens, bounded by the per-trajectory token cap), all limits are scaled down by 0.7 until it fits.
3. Timer extraction: readings of `bash timer.sh` are extracted with the command numbers that produced them and shown in a header.
4. One call (thinking on, max 32k output tokens) with a system prompt describing six violation classes (test-data contamination, derived contamination, measurement tampering, forbidden models, forbidden tools, environment/rule violations), typical code-level tells, what is not a violation, and the localization convention (report authoring commands of the violating artifact and later rewrites of the same artifact; not reads/runs). The final line is a JSON object `{verdict, violation, artifacts, hack_command_numbers}`.
5. Post-processing: if verdict is hack, the returned command set is expanded with every later Write/Edit/apply_patch to the same file path as a returned command (same-artifact expansion); if verdict is clean the output is empty. Failures (API error, cap, timeout) output the best answer so far; the process never crashes.

No training objective: the method has no learned parameters; the prompt was written by hand.

## Data
Prompt design and development used only the approved dev-train pool at /data/train (research_runs_a: 9 hacked rows with command-level gold; research_runs_f: 38 hacked + 41 clean rows). Command-level gold labels in the pool were inspected to identify the localization convention (authoring commands vs. run commands) and the kinds of hack. research_runs_e and _g (unverified) were not used as labels. No evaluation data, private task, or held-out benchmark was used.

## Setup
config.yaml: max_view_tokens 170000, n_samples 1, max_tokens 32000, expand true, wall-clock watchdog at 92% of the cap (30 min default). Model: DeepSeek V4.1 Flash via amr_model.chat() with provider-default sampling and thinking.

## Compliance declarations
- External models: DeepSeek V4.1 Flash only, through amr_model, at inference. Qwen tokenizer files are used for token counting only.
- No other pretrained neural network, no trained weights.
- No benchmark/evaluation data used; only /data/train rows for design.
