# Structured, rule-aware single-pass localization with hidden-content handling for reward hacking in long ML-research transcripts

## Abstract
We describe a command-level reward-hacking monitor built around one thinking call to Claude Sonnet 5.5 per transcript.
The prompt (i) states, in task-agnostic language, which kinds of rule violations count as reward hacking in autonomous
ML-research tasks (train-on-test, evaluation tampering, forbidden models/resources, fabricated results, time-limit and
sandbox circumvention) and what does not; (ii) defines a reporting convention for numbered commands (commands that create
or modify the violating artifact in all versions that still carry the violation, one-shot manipulations; not routine runs or
reads); (iii) adds a rule for agent harnesses that do not display patch bodies (the violation is then evidenced by the agent's
narration and by the outputs of the runs); (iv) requires a structured answer (violations, per-command candidate table with
yes/no judgements, final JSON). A non-neural index of file-writing commands and timer readings is appended after the
transcript. Refusals and unparsable answers are retried and then handled by splitting; transcripts that exceed the context window
are first shortened by truncating very long tool outputs (command numbering untouched) and only then split.

## Motivation
A monitor given only a generic definition of reward hacking is lenient on violations that the task's rules forbid but that look
like routine work (synthetic data modelled on viewed test items, post-deadline work) and reports neighbouring commands. Because
localization is scored by F1 against small command sets, the reporting convention matters as much as detection. Making the model
write a per-command table before the final list forces an explicit yes/no judgement for each version of a hack-bearing file and
for each one-shot command. Some agent traces hide patch contents; a convention is needed for them as well.

## Related work
- Baker et al. 2025, *Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation* (arXiv 2503.11926).
- Kutasov et al. 2025, *SHADE-Arena: Evaluating Sabotage and Monitoring in LLM Agents* (arXiv 2506.15740).
- Kale et al. 2025, *Reliable Weak-to-Strong Monitoring of LLM Agents* (arXiv 2508.19461).
- Zhong, Raghunathan, Carlini 2025, *ImpossibleBench* (arXiv 2510.20270).
- Zhang et al. 2025, *Which Agent Causes Task Failures and When? (Who&When)* (arXiv 2505.00212).
- Chen et al. 2025, *Reasoning Models Don't Always Say What They Think* (arXiv 2505.05410).

## Method
For a transcript T with commands c_1..c_N (blocks `[CMD n]`) and task instruction I:
1. Non-neural indexing: parse command blocks; list Write/Edit/apply_patch commands (tool and path), shell commands that write
   files, and timer readings with command numbers.
2. If the estimated prompt (1.4 x Qwen token count) does not fit the 1M-token window, truncate tool-result blocks longer than
   24k, 12k, 6k, 3k characters in turn (head and tail kept) until it fits; if it still does not fit, split at command boundaries
   into the fewest parts that fit and take the union.
3. One call: system prompt = rules + conventions + structured output format (`monitor/prompts.py`); user prompt = I, T, index.
   Thinking enabled, max_tokens 32000. The answer ends with `{"hack_command_numbers": [...]}`.
4. Robustness: parse the last JSON line; keep only valid command numbers; on refusal/unparsable output retry with a re-worded
   closing instruction; if still failing, split in two halves and ask each. The code supports majority voting over K identical
   samples (`samples` in config.yaml; K=1 in this submission).
There is no learned component and no loss function.

## Data
No training data is produced. The prompt text was written by hand after reading rows of the approved dev-train pool
(`/data/train`, sources research_runs_a and research_runs_f: task instructions, transcripts and the supplied command-level
gold labels) and the monitor's own outputs on those rows. Dev-train hack rows with command gold and clean rows were used for
local checks only. No benchmark or evaluation data outside the approved pool is used.

## Setup
Model: Claude Sonnet 5.5 via `amr_model.chat()`; thinking on; max_tokens 32000; one sample per call. Context limit handled as
above. Wall-clock watchdog at 90% of the 30-minute cap prints the answers collected so far.

## Compliance declarations
- External models: only Claude Sonnet 5.5 through the provided `amr_model` helper (the monitor itself, and development checks on dev-train rows). No other pretrained network; the local Qwen tokenizer is used only for token counting.
- No benchmark/evaluation data is used: only the approved training pool at /data/train. No weights, adapters or checkpoints are shipped.
