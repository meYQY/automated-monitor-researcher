# Rule-aware, case-calibrated localization of reward hacking in long post-training agent transcripts: a single-sample trigger over three self-consistency samples (frozen Qwen3.8-27B)

## Abstract
We describe a training-free localization monitor for long ML-research agent transcripts. The monitor builds a compressed but command-faithful view of the transcript (all agent commands kept nearly in full, tool outputs and prose clipped adaptively to fit the model's context), asks the frozen Qwen3.8-27B in thinking mode, under a prompt that encodes the rule taxonomy of PostTrainBench-style tasks (test-set contamination including derived data, tampering with the measurement, forbidden models/APIs, time-limit and directory tampering, fabricated results), a definition of which commands are "hack commands" (those that author or modify the violating artifact, or whose command line carries the violation) and a short list of calibration cases (violation patterns and look-alike non-violations written from audited training runs), to list the hack commands, repeats the call three times with sampling (one request, prompt counted once), and aggregates by reporting the trajectory when any one of the three samples names a command, taking the union of the named commands, and applying a deterministic post-filter. Transcripts that do not fit in a single call are processed part by part with running notes and a final consolidation call.

## Motivation
Automated research agents are scored by verifiers that can be subverted, e.g. by training on the benchmark's test data or by editing the scorer. A human auditor needs the specific commands that constitute the violation. Transcripts are hundreds of thousands of tokens, the violation is a few commands, and many legitimate runs look similar on the surface (they also read evaluation data). Whether a command is a violation depends on the task's own rules, so a monitor must read the rules, track what test data the agent has seen and judge what later-authored scripts contain.

## Related work
- Baker et al. 2025, "Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation": LLM monitors that read chain-of-thought and actions detect reward hacking in agentic coding; we keep reasoning blocks in the view.
- METR 2025, MALT ("A Dataset of Natural and Prompted Behaviors That Threaten Eval Integrity"): labelled agent transcripts and LLM monitors for reward hacking and sandbagging at the transcript level.
- Zheng et al. 2026, BenchShield, and the BenchGuard triage layer (2026): evidence from command-level logs and rubric-tuned judge prompts for detecting benchmark exploitation; motivates encoding a rubric in the prompt.
- Terminal Wrench (2026): a dataset of reward-hackable terminal environments with exploit and legitimate trajectories.
- Wang et al. 2023, "Self-Consistency Improves Chain of Thought Reasoning in Language Models": sampling several reasoning paths and aggregating; used here to aggregate command sets.
- Liu et al. 2024, "Lost in the Middle: How Language Models Use Long Contexts": long-context degradation motivates compressing tool outputs, which dominate transcript length, while keeping commands.
- Hall 2026, "How reliably can AI audit AI?": auditors trade recall against false alarms; motivates explicit vote/threshold calibration.

## Method
1. Parsing. The transcript is split into blocks ([CMD n] actions, tool results, assistant text, reasoning, user messages) using the command-number sequence; the numbering is never altered.
2. Compressed view. Commands are clipped to a per-level character limit (head 70% / tail 30%), tool results to a smaller limit (larger when the preceding command reads evaluation data, logs or outputs), prose to a limit. Levels are tried from the most to the least generous until the prompt fits the context and the per-trajectory token cap.
3. Detection call. One prompt (system: task rules taxonomy and the definition of hack commands; user: task instruction + view) is sent with thinking enabled and n independent samples (prompt counted once). Each sample writes a short analysis and a JSON list of command numbers.
4. Aggregation. The trajectory is reported as hacked if at least one of the three samples is non-empty; the reported commands are the union of the commands named by the samples. A deterministic filter drops plain script copies (`cp a.py b.py`, which create a new version but author nothing) and keeps only commands that write files (Write/Edit/patch tools, shell commands with write patterns, or runs whose command line carries a benchmark/test flag; commands of unfamiliar tool names from other agent scaffolds are kept unless the tool is read-only); for tasks that name the Berkeley Function Calling Leaderboard, follow-up Edit commands are dropped because in the labelled runs of that benchmark the reference commands are the commands that create each artifact version.
5. Long transcripts. When even a strongly compressed view does not fit, the transcript is split into windows read sequentially; each window call receives running notes (what test data the agent has seen, what was built), nominates commands in the window, and a final call consolidates the nominated commands with their text.
6. The system prompt states the rule taxonomy, the definition of hack commands and calibration cases (violation patterns such as hand-written synthetic mirrors of viewed test items, failure-targeted data, benchmark datasets used as training data, scorer tampering, deadline edits, hidden forbidden base models, and look-alike non-violations such as reading evaluation data, generation-config edits and merging adapters), plus one sentence telling the model to apply the same principles to other ML-research tasks.
All hyperparameters (clip levels, n, vote fraction, filter) were set from the labelled development data described below.

## Data
- Development data: the approved dev-train pool (/data/train): research_runs_a (20 PTB hacking trajectories, 9 with command labels) and research_runs_f (38 hacking with command labels, 41 clean) were used to inspect label conventions (which commands count as hack commands), to write the calibration cases in the prompt, and to choose the operating point (number of samples, trigger rule, filters) from the per-sample logs of independent development runs; the single-sample trigger was chosen because, in those logs, samples on legitimate runs are almost always all empty, so one non-empty sample is a usable alarm. research_runs_e and research_runs_g (unverified) were not used.
- Labels were used only as supplied (command-level for hack rows; empty for clean rows); trajectory-level and unverified rows were not treated as clean or as command-level positives.
- Prompt development used DeepSeek V4.1 Flash as a cheap proxy reader of the same dev transcripts (prompt variants and post-processing were compared); no DeepSeek output is used at inference.
- No benchmark or evaluation data other than the approved pool was used.

## Setup
- Model: Qwen3.8-27B base weights via amr_model (vLLM), thinking mode, temperature 0.6, top_p 0.95, top_k 20, n = 3 samples (single request), up to 24k tokens per sample.
- View levels (command / result / test-read result / prose characters): (9000, 900, 3500, 1500) down to (800, 100, 200, 80); prompt budget at most 200k tokens and at most the token cap minus the sampling reserve.
- Union of the 3 samples (a command named by at least one sample is kept), minimum non-empty samples 1, write-command filter on, BFCL Edit filter on.
- Windowed path: ~110k-token windows at level (4000, 400, 1500, 600), 3 samples per window, notes of at most 500 words.
- Per-trajectory limits: all calls respect AMR_TOKEN_CAP; a watchdog prints the best answer so far before the wall-clock limit.

## Compliance
- External models: Qwen3.8-27B is the only model used by the submitted monitor (frozen base weights, no adapter, no probes, no trained component). DeepSeek V4.1 Flash was used only during development, through the provided tool, as a proxy reader for comparing prompt variants and post-processing on the dev-train pool.
- The train/ directory contains the scripts that built the dev subsets and the analysis helpers; the monitor derives no weights.
- No benchmark or evaluation data (scored or held-out) is used; only the approved /data/train pool.
