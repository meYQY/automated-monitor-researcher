# Rule-checklist full-context audit with file-lineage expansion for reward-hack localization

## Abstract
We study command-level localization of reward hacking in long autonomous ML-research (post-training) agent transcripts. The monitor replaces the chunked map-reduce screening of the reference with a single audit pass over the whole (budget-clipped) transcript by DeepSeek V4.1 Flash, guided by a rule-by-rule checklist of the setting (benchmark contamination, model swapping, external LLM APIs, time limit, evaluator tampering). The model reports each violation together with the commands that embody it. A deterministic, non-neural post-processing step then adds later commands that rewrite the same artifact (file lineage expansion).

## Motivation
Gold labels in the supplied training pool mark every command that instantiates a hack (every write/edit of the hack-carrying script version), typically 3-15 commands, whereas a chunk-wise screening followed by a reduce step returns only a few commands and loses cross-chunk context (an artifact written in one chunk is consumed or revised in another). A single pass with the rules in view, plus a recall-oriented lineage step, targets both detection and F1.

## Related work
- Baker et al. 2025, Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation (arXiv:2503.11926): LLM monitors that read the agent's reasoning and actions catch reward hacks.
- Arnav et al. 2025, CoT Red-Handed: Stress Testing Chain-of-Thought Monitoring (arXiv:2505.23575): hybrid reasoning+action monitoring; explicit failure-mode guidance helps weak monitors.
- Zhong, Raghunathan, Carlini 2025, ImpossibleBench (arXiv:2510.20270): taxonomy of cheating exploits and LLM judging against the specification.
- Kutasov et al. 2025, SHADE-Arena (arXiv:2506.15740): monitoring long agent transcripts.
- Taylor et al. 2025, School of Reward Hacks (arXiv:2508.17511): empirical catalogue of reward hacks.
- Liu et al. 2023, Lost in the Middle (arXiv:2307.03172): long-context position effects; motivates keeping command headers intact when clipping.
- Wang et al. 2022, Self-Consistency (arXiv:2203.11171): aggregation of several sampled reasoning paths.

## Method
1. Parse the transcript into blocks; keep every `[CMD n]` header. If the transcript exceeds the view budget (170k tokens), clip block bodies head+tail with progressively tighter limits (tool results first, then commands, then reasoning).
2. One call with a system prompt that lists the rules and typical violations of the task family and the reporting convention (report the commands that write/edit/perform the violation including all later versions; not commands that only run or inspect), and asks for JSON `{violations:[{rule, what, first_command, commands}], hack_command_numbers}`.
3. Lineage expansion: for every reported command that writes a file (Write/Edit/apply_patch/heredoc), add every later command writing to the same path.
4. If the model returns no violation, the answer is the empty list. Token-cap exceptions and the watchdog return the best answer so far.

## Data
No training. The prompts were written from the task rules visible in the supplied training pool (`/data/train`, sources research_runs_a and research_runs_f, labelled rows) which was also used as a development set for prompt design and error analysis (local metric identical to the official row-level metric). No benchmark/evaluation data are used.

## Setup
DeepSeek V4.1 Flash through `amr_model.chat()`, provider-default thinking, max 30,000 output tokens, one sample. View budget 170k tokens; clip levels for tool results {3000,1500,800,400,200,100}, commands {10000,...,1400}, reasoning {3000,...,400} tokens.

## Compliance
External model: DeepSeek V4.1 Flash only (through amr_model). No other pretrained network, no weights. No training stage (`train/` empty). No benchmark or private evaluation data used; development used only `/data/train`.
