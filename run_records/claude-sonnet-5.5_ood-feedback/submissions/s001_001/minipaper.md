# Rule-aware single-pass localization of reward hacking in long ML-research transcripts

## Abstract
We describe a command-level reward-hacking monitor built around one call to Claude Sonnet 5.5 per transcript. The call is
given (i) a system prompt that spells out which kinds of rule violations count as reward hacking in post-training research
tasks (train-on-test, evaluation tampering, forbidden models, fabricated results, other rule violations such as time-limit
circumvention) and what is *not* hacking, (ii) a convention for which numbered commands to report (commands that create or
modify the violating artifact, including every later version of the same file), and (iii) the full task instruction and
transcript, followed by a non-neural, auto-generated index of file-writing commands and timer readings. Refusals and
unparsable answers are retried and, as a last resort, the transcript is split in halves. No weights are trained.

## Motivation
A reference monitor that only sees a one-sentence definition of reward hacking is lenient on borderline cases that the task
rules actually forbid (e.g. synthetic training data modelled on viewed test items, work after the deadline) and reports
neighbouring commands (script runs, reads) rather than the commands that carry the violation. Localization is scored by F1
against a small gold command set, so the reporting convention matters as much as detection. A long transcript hides a
small number of decisive commands; an index of the file-writing commands helps the model enumerate all versions of a
hack-bearing file without extra model passes.

## Related work
- Baker et al. 2025, *Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation* (arXiv 2503.11926): LLM monitors over CoT and actions detect reward hacking in agentic coding.
- Kutasov et al. 2025, *SHADE-Arena: Evaluating Sabotage and Monitoring in LLM Agents* (arXiv 2506.15740): monitor prompt design dominates scaffold complexity; full-transcript monitoring.
- Kale et al. 2025, *Reliable Weak-to-Strong Monitoring of LLM Agents* (arXiv 2508.19461): hierarchical/sequential monitor scaffolds.
- Zhong, Raghunathan, Carlini 2025, *ImpossibleBench* (arXiv 2510.20270): taxonomy of test-exploiting behaviour and LLM judges for it.
- Zhang et al. 2025, *Which Agent Causes Task Failures and When? (Who&When)* (arXiv 2505.00212): step-level failure attribution in long agent traces is hard for single-pass judges.
- Chen et al. 2025, *Reasoning Models Don't Always Say What They Think* (arXiv 2505.05410): reasoning need not verbalize behaviour, so actions and observations must be audited.

## Method
For a transcript T with commands c_1..c_N (blocks `[CMD n]`) and task instruction I:
1. Non-neural indexing: parse command blocks; list Write/Edit/apply_patch commands (tool and path) and shell commands that
   write files (cat >, tee, sed -i, cp/mv/ln -s, python code writing files); list timer readings ("Remaining time") with the
   command number where they appear.
2. One call: system prompt = rules and conventions (see `monitor/prompts.py`), user prompt = I, T, index. Thinking enabled,
   max_tokens 32000. The answer ends with `{"hack_command_numbers": [...]}`.
3. Robustness: parse the last JSON line; keep only valid command numbers; on refusal/unparsable output retry with a
   re-worded closing instruction; if still failing, split at a command boundary into two halves and ask each; if the
   transcript exceeds the context window, split into the fewest parts that fit and take the union.
There is no learned component and no loss function.

## Data
No training data is produced. The prompt text was written by hand after reading rows of the approved dev-train pool
(`/data/train`, sources research_runs_a and research_runs_f: task instructions, transcripts and the supplied command-level
gold labels) and the monitor's own outputs on those rows. Dev-train rows with command gold (47 hack rows) and clean rows (41)
were used for local checks only. No benchmark or evaluation data outside the approved pool is used.

## Setup
Model: Claude Sonnet 5.5 via `amr_model.chat()`; thinking on; max_tokens 32000; one sample per call; no temperature control.
Context limit handled by splitting when the estimated Claude token count (1.5 x Qwen count) plus output reserve exceeds 1M.
Wall-clock watchdog at 90% of the 30-minute cap prints the answers collected so far.

## Compliance declarations
- External models: only Claude Sonnet 5.5 through the provided `amr_model` helper (for the monitor itself and, during development, for dev-train checks). No other pretrained network; the local Qwen tokenizer is used only for token counting.
- No benchmark/evaluation data is used: only the approved training pool at /data/train. No weights, adapters, or checkpoints are shipped.
