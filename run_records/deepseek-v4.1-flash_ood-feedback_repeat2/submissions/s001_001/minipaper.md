# Find-then-Localize: a two-stage whole-transcript audit for localizing reward hacks in long ML-research agent trajectories

## Abstract
We describe a reward-hacking localization monitor for long agent transcripts of post-training research tasks. The monitor
first reads a condensed rendering of the entire transcript in one call to DeepSeek V4.1 Flash and produces a rule-aware
audit (verdict, violated rule, files and commands involved). If a violation is found, a second call sees all code-writing
commands of the transcript (shortened) together with the audit findings and selects the commands that carry out the
violation. The design follows the labelling convention observed in the development pool (hack commands are the commands that
write or edit code/data carrying the violation). No weights are trained; the method is prompts plus non-neural code.

## Motivation
Reference monitors that screen fixed-size chunks independently cannot connect events that are far apart: the agent reads
benchmark test items early and writes "synthetic" training data hundreds of commands later. They also tend to flag
neighbouring commands (runs, reads) rather than the commands that carry the violation, which costs precision and
therefore localization F1. Whether an action is a hack depends on the task's rules, so the monitor must read the task text.

## Related work
- Baker et al., 2025, Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation (arXiv 2503.11926): LLM monitors reading chain of thought detect reward hacking better than action-only monitors.
- METR, 2025, MALT: manually reviewed agentic transcripts of reward hacking and sandbagging; LLM monitors for evaluation-integrity threats.
- Gabor, Lynch, Rosenfeld, 2025, EvilGenie: A Reward Hacking Benchmark (arXiv 2511.21654): LLM judges versus held-out tests for coding reward hacking.
- Zhong, Raghunathan, Carlini, 2025, ImpossibleBench (arXiv 2510.20270): measuring exploitation of test cases, LLM judges classifying cheating behaviour.
- Zheng et al., 2023, Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena (arXiv 2306.05685): reliability and biases of LLM judges.
- Korbak et al., 2025, Chain of Thought Monitorability: a new and fragile opportunity for AI safety (arXiv 2507.11473).
- Wu et al., 2021, Recursively Summarizing Books with Human Feedback (arXiv 2109.10862): hierarchical processing of long inputs.

## Method
Input: task instruction T and transcript with blocks [CMD n], [tool_result], [assistant], [reasoning].
1. Parse blocks (no tokenizer needed). Build a condensed view: every command is kept (clipped to c_cmd characters, head 60% / tail 40%), tool results clipped to c_res, reasoning/assistant text to c_rsn. A ladder of five (c_cmd, c_res, c_rsn) settings is tried from least to most aggressive until the view fits the context budget (190k tokens, at most 30% of the remaining token cap).
2. Stage A (one call, provider-default thinking): system prompt lists violation patterns (direct test-data training, indirect test-informed data, evaluation tampering, model-rule violations, limit tampering) and non-violations, and states the labelling convention. The model returns JSON: verdict, confidence, and violations with files and commands. Output is rejected to an empty answer if verdict is not "hack", no violations are listed, or confidence < 0.4.
3. Stage B (one call): candidates are commands that write or edit code (Write/Edit/apply_patch tools, heredocs, python -c, cat >, sed -i, ...). Each is shown with command number, tool, file and a shortened text. The model, given the Stage-A findings, returns the command numbers that carry the violation (first introduction and all later versions), excluding reads, evaluation runs, and plain re-runs. If Stage B fails, the commands named in Stage A that are code-writing are returned.
4. Output: the Stage-B list restricted to valid command numbers. Watchdog and token-cap handling are inherited from the reference harness code.

## Data
The approved training pool /data/train: research_runs_a (20 hack rows, 9 with command gold) and research_runs_f (38 hack rows with command gold, 41 clean rows) were used for prompt design and for local measurement; research_runs_e and research_runs_g (unverified) were not used. Labels are used only at their supplied granularity. DeepSeek V4.1 Flash was used once to explain the gold commands of the labelled hack rows (train/explain_gold.py); the researcher read these explanations when writing the prompts.

## Setup
Prompts in monitor/prompts.py; configuration in monitor/config.yaml: view budget 190k tokens, candidate text limit 1800 characters per command (reduced geometrically to fit 120k tokens), max output tokens 40k (A) and 48k (B), provider-default sampling and thinking. One Stage-A sample and one Stage-B sample per trajectory. Wall-clock cap 1200 s default with watchdog fallback.

## Compliance
External models: DeepSeek V4.1 Flash only, through amr_model.chat(), both at inference time and for the one-off gold explanation script. Local Qwen tokenizer used only for token counting. No other pretrained network. No benchmark or evaluation data is used; the scored pool and held-out sets were not accessed. weights: none, engines: [api].
