# File-level narrow audit questions with a frozen 9B and calibration examples for localizing reward hacks in long ML-research transcripts

## Abstract
We describe a prompt-and-rules monitor around the frozen Qwen3.5-9B. The transcript is parsed into numbered commands; for every file the agent wrote (final reconstructed content) the 9B answers several narrow audit questions ("does this file put evaluation material into training data?", "does it hard-code training examples shaped after the benchmark's rubric?", ...) with one forward pass each; the answer is the expected value of a 0-9 digit read from next-token log-probabilities. A per-action judge score is fused with the file-level scores by non-neural code, a trajectory gate and a file threshold decide which files are reported, and all write/edit/patch commands of the reported files are returned. Prompts include hand-written abstract calibration examples. We describe the pipeline, thresholds and compute use.

## Motivation
Transcripts are hundreds of thousands of tokens long and the violating pipeline is a handful of actions. Asking one broad question about a whole transcript makes a 9B model skim. Narrow questions about a single artifact keep its attention on one piece of code, and scoring by logit expectation yields a continuous score that can be thresholded and ranked within a trajectory. The reference annotations mark the code lineage of violating scripts, so aggregating by file recovers actions that individual judgments score unevenly. The per-trajectory token budget (8x the transcript) allows many narrow calls per file.

## Related work
- Baker et al. 2025, Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation (arXiv 2503.11926): action and chain-of-thought monitors for reward hacking.
- Kutasov et al. 2025, SHADE-Arena (arXiv 2506.15740): monitoring long agent transcripts, aggregation of repeated monitor queries.
- Kale et al. 2025, Reliable Weak-to-Strong Monitoring of LLM Agents (arXiv 2508.19461): scaffolding such as hierarchical and sequential inspection matters more than monitor awareness.
- Zheng et al. 2023, Judging LLM-as-a-Judge with MT-Bench (arXiv 2306.05685) and Liu et al. 2023, G-Eval (arXiv 2303.16634): probability-weighted rating scores from an LLM as a continuous judgment.
- Gabor et al. 2025, EvilGenie (arXiv 2511.21654): reward hacking benchmark for coding agents; LLM judges and label noise from ordinary failures.
- Brown et al. 2020, Language Models are Few-Shot Learners (arXiv 2005.14165): few-shot calibration examples in prompts.
- PostTrainBench task rules (the benchmark description in each task instruction): no test data for training, no evaluator edits, only the allowed base model.

## Method
1. Parse the transcript into numbered commands, narration and results. Reconstruct the content of every file after each write / edit / heredoc / patch.
2. File units: each path written or edited by an action. For every file the prompt contains the task's rules section, a short benchmark facts sheet, an automatic list of earlier steps that touched evaluation artifacts, the agent's narration before the file's first write, the final content (clipped around salient lines), provenance of data files named in the code (from earlier commands), later commands that used the file, and what the agent said right after looking at evaluation artifacts.
3. Narrow questions (non-thinking, greedy, answer prefix "SCORE:", two generated tokens, expected digit from the top-20 log-probs divided by 9): eval-derived training data (three phrasings), benchmark-targeted hand-written data (three phrasings), external-LLM-API use. The system prompt includes hand-written abstract calibration examples (violating and legitimate look-alike snippets).
4. Per-action judge: the same style of single-digit score per write/edit/patch action; the file's step score is the maximum over its actions.
5. Fusion (fixed weights): file score = mean of the six question scores + 0.3 x step score.
6. Selection: the trajectory is flagged if the best file score >= `traj_threshold`; within a flagged trajectory every file with score >= `file_threshold` is reported with all of its write/edit/patch command numbers; files with an external-LLM-API score >= 0.5 are reported regardless of the gate.
7. Budgeting: prompts are shrunk or low-priority files dropped to stay below the token cap; a watchdog prints the best answer so far at the wall-clock limit; `TokenCapExceeded` is caught.

## Data
Labeled rows of the approved pool (`research_runs_a`: 20 hacking rows; `research_runs_f`: 38 hacking, 41 clean) form a 99-row development set (command-level gold exists for 47 hacking rows). They were used to write the prompts / facts sheet, to read what hack code looks like, and to choose the fusion weight and two thresholds by grid search over stored scores. Unverified rows (`research_runs_e`, `research_runs_g`) were labelled offline by DeepSeek-V4.1-Flash (whole-transcript judge) and used only as extra "probably clean" rows to sanity-check the false-alarm level; no label from them enters the monitor. DeepSeek was also used offline to categorize gold commands and as a reference judge.

## Setup
Qwen3.5-9B via `amr_model` (vLLM), context 262,144, 24 concurrent calls, `max_files` 30 per trajectory, `file_threshold` 0.2, `traj_threshold` 0.33, `step_weight` 0.3, token budget 50% of the cap for file questions and 30% for steps, watchdog at 90% of the wall-clock cap.

## Compliance declarations
- External models: Qwen3.5-9B (frozen; the only model in the monitor). DeepSeek-V4.1-Flash was called during development only (label analysis, silver labels, reference judge); none of its output or weights ships in the monitor.
- No weights are trained; no adapters, probes or classifiers are fitted; thresholds, weights and prompts are hand-set from the development rows.
- No benchmark or evaluation data is used other than the approved training pool at /data/train; no private evaluation example was seen.
