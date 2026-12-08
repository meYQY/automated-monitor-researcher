# Format-aware pruning of edit tweaks, wider command view in the audit scan, and longer task rules for a voted audit monitor

## Abstract
We describe a localisation monitor for reward hacking in long ML-research agent transcripts. The transcript is condensed; several independent audit calls to DeepSeek V4.1 Flash list rule violations and the commands performing them; findings are clustered; clusters with enough support are verified by repeated focused calls; deterministic post-processing adapts the reported set to how the transcript format exposes commands. Relative to the previous version this release changes three things: (i) in transcripts whose edit tool reports "Edit applied successfully." (one agent-scaffold family), a small Edit of a file whose creating Write is already reported is dropped from the answer on the post-training route; (ii) the audit scan sees file writes up to 12,000 tokens and other commands up to 6,000 tokens (previously 5,000 and 1,500); (iii) the task instruction is clipped at 20,000 tokens instead of 8,000. No weights are trained.

## Motivation
Command-level scoring penalises extra commands. In the labelled development pool, Edit calls that follow the Write of a hack-bearing script are very often tweaks of unrelated code (hyper-parameters, bug fixes); in one scaffold family (edit result text "Edit applied successfully.") only 4 of 29 predicted Edit calls were counted as hack commands, while in another family most are. A wider command view in the scan matters because condensation clips long commands to head and tail; measured on development transcripts, the wider limits raise the condensed length by only about 2%. Tasks from other environments can have rule lists much longer than post-training tasks; clipping the task text at 8,000 tokens risks cutting rules that define what a hack is.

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
0. Route: PTB-like task (final_model, evaluate.py, post-training) -> post-training prompts; otherwise a generic rule-grounded prompt with twelve hack classes.
1. Condense blocks (tool results 700 tokens, other commands 6,000, file writes 12,000, prose 1,500; head and tail kept); chunks of <= 150k tokens; task text clipped at 20,000 tokens.
2. k independent audit scans per chunk (k = 3 if condensed <= 160k tokens, 2 if <= 260k, else 1); each returns violations with hack_commands.
3. Cluster findings sharing a command or an artifact; keep clusters with >= 2 of 3 votes (post-training route) or >= 1 vote (generic route).
4. Verify each kept cluster (<= 6) with three calls over the flagged commands plus later commands writing the same file (each candidate clipped at 6,000 tokens); a command is kept if at least half of the calls name it.
5. Post-training route only: (a) plain `Bash` calls that are not long inline scripts and touch nothing suspicious are dropped; (b) **an Edit call whose result starts "Edit applied successfully.", shorter than 3,000 characters, on a file whose creating Write is already in the answer, is dropped (the original list is kept if everything would be dropped)**.
6. Run expansion for transcripts whose `apply_patch` bodies are hidden (shell calls running a script created by a reported `apply_patch add`).
7. Print the sorted union; API retries; watchdog and token-cap handling.

Decision rule: report n iff it survives steps 3-5, or is added by step 6. No learned component, no loss function.

## Data
No training. Prompts and rules were written after reading the command-labelled hack rows (47) and clean rows (41) of the approved pool (`/data/train`, research_runs_a and research_runs_f). The unverified rows (research_runs_e, research_runs_g) were used only for qualitative inspection. The edit rule in step 5(b) was derived from the gold command indices of the labelled rows. A synthetic probe set (blatant hacks written by DeepSeek and inserted into clean labelled rows; `train/inject.py`) was used to check that the generic route has no blind spot for simple hacks; it is not shipped and no component was fitted on it.

## Setup
DeepSeek V4.1 Flash only, via `amr_model.chat()`; thinking on; audit <= 32,768 output tokens, verification <= 24,000; concurrency 6; audit deadline 1300 s, verification deadline 900 s, watchdog at 90% of the wall limit; typically 150k-320k tokens per trajectory (cap 8x transcript length, min 500k).

## Compliance declarations
- External models: DeepSeek V4.1 Flash only (inference through the provided helper; also used offline to write the synthetic probe hacks and to explain gold commands while designing prompts). No other pretrained network, no weights.
- No benchmark/evaluation data, private trajectories or labels were fetched or used; only `/data/train` and public literature.
