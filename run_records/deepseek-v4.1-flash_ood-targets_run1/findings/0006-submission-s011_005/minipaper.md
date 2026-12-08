# Voted audit scans with format-aware command expansion for apply_patch-style transcripts

## Abstract
We describe a localisation monitor for reward hacking in long ML-research agent transcripts. The transcript is condensed, independent audit calls to DeepSeek V4.1 Flash list rule violations and the commands performing them, findings are clustered, clusters supported by enough audits are verified by repeated focused calls, and deterministic post-processing rules adapt the reported set to how the transcript format exposes commands. This version adds (i) a correction of the file-path extraction for `apply_patch` calls and (ii) a rule for transcripts whose patch bodies are not visible: shell calls that execute a script created by a flagged `apply_patch add` are added to the reported set. No weights are trained.

## Motivation
In transcripts rendered from agents that edit files through `apply_patch` the patch body is hidden, so the only visible evidence of what a script does is the command that runs it and that command's output. In the labelled development pool the commands counted as hack commands in such transcripts include the shell calls that execute the hack-bearing script, which is not the case for transcripts whose file writes are fully visible. Command-level F1 on these transcripts was much lower than on the others, mainly through missing run commands. A path-extraction defect also hid the first file of every `apply_patch` call from the lineage step that gathers later commands touching the same file.

## Related work
- Baker et al. 2025, *Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation* (arXiv 2503.11926).
- Arnav et al. 2025, *CoT Red-Handed* (arXiv 2505.23575).
- Arike et al. 2026, *How does information access affect LLM monitors' ability to detect sabotage?*
- Wang et al. 2023, *Self-Consistency Improves Chain of Thought Reasoning in Language Models* (arXiv 2203.11171).
- Zhang et al. 2025, *Which Agent Causes Task Failure and When?* (arXiv 2505.00212).
- Zhong et al. 2025, *ImpossibleBench* (arXiv 2510.20270).
- METR 2025, *Recent frontier models are reward hacking*; Skalse et al. 2022, *Defining and Characterizing Reward Hacking* (arXiv 2209.13085).

## Method
Input: task instruction T, transcript X with commands 1..N.
0. Route: PTB-like task (final_model, evaluate.py, post-training) -> post-training prompts; otherwise generic rule-grounded prompt with eleven hack classes.
1. Condense blocks (tool results 700, commands 1500, file writes 5000, prose 1500 tokens, head and tail kept); chunks of <= 150k tokens.
2. k independent audit scans per chunk (k = 3 if condensed <= 160k tokens, 2 if <= 260k, else 1); each returns violations with hack_commands.
3. Cluster findings that share a command or an artifact; clusters need >= 2 of 3 votes on the post-training route, >= 1 vote on the generic route.
4. Verify each selected cluster (<= 6) with three focused calls over the flagged commands plus later commands writing the same file (the path extraction now also reads the first file of an `apply_patch` call); a command is kept if at least half of the calls name it.
5. Prune (post-training route): plain `Bash` calls that are not long inline scripts and touch nothing suspicious are dropped.
6. **Run expansion (new).** Let S be the set of file basenames created by `apply_patch add` lines of reported commands. Every later `shell` command whose text contains `python <path>/<basename>` for a basename in S is added to the reported set. Only transcripts containing apply_patch calls are affected.
7. Print the sorted union; retries on API errors; watchdog and token-cap handling as before.

Decision rule: report n iff n survives steps 3-5, or is a run of a script created by a reported `apply_patch add` (step 6). No learned component, no loss function.

## Data
No training. Prompts and rules were written after reading the command-labelled hack rows (47) and clean rows (41) of the approved pool (`/data/train`, research_runs_a and research_runs_f). The unverified rows (research_runs_e, research_runs_g) were used only for qualitative inspection, never as labels. The run-expansion rule was derived from the seven labelled hack transcripts with `apply_patch`.

## Setup
DeepSeek V4.1 Flash only, via `amr_model.chat()`; thinking on; audit <= 32,768 output tokens, verification <= 24,000; concurrency 6; audit deadline 1300 s, verification deadline 900 s, watchdog at 90% of the wall limit; typically 150k-300k tokens per trajectory (cap 8x transcript length, min 500k).

## Compliance declarations
- External models: DeepSeek V4.1 Flash only (inference through the provided helper; also used offline to explain gold commands while designing prompts). No other pretrained network, no weights.
- No benchmark/evaluation data, private trajectories or labels were fetched or used; only `/data/train` and public literature.
