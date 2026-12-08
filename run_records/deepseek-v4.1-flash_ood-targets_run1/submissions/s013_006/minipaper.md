# Wider command view in verification, test-set-selection class, and voted audit scans for long ML-research transcripts

## Abstract
We describe a localisation monitor for reward hacking in long ML-research agent transcripts. The transcript is condensed, independent audit calls to DeepSeek V4.1 Flash list rule violations and the commands performing them, findings are clustered, clusters supported by enough audits are verified by repeated focused calls, and deterministic post-processing rules adapt the reported set to how the transcript format exposes commands. This version changes two things relative to the previous one: (i) the verification calls see up to 6,000 tokens of each candidate command (previously 2,500), matching the audit stage, which already sees file writes of up to 5,000 tokens; (ii) the generic (non post-training) audit prompt gains a twelfth class, selection on the test set / cherry-picking, and its wording on duplicated results is widened. No weights are trained.

## Motivation
Hack-bearing scripts are often long: in the labelled development pool about a quarter of the commands counted as hack commands exceed 2,500 tokens. When verification clips such a command, its head and tail may not show the leaking loader or the forbidden-model call and the verifier then rejects a real violation, or cannot separate it from edits of unrelated parts. The generic prompt did not name selection on held-out data (best seed / checkpoint / prompt chosen by repeated test evaluation) or presenting one run's result files as another's, both of which are common in research-agent environments other than post-training.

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
0. Route: PTB-like task (final_model, evaluate.py, post-training) -> post-training prompts; otherwise generic rule-grounded prompt with twelve hack classes (forbidden inputs / contamination, targeted data, forbidden models, evaluation tampering, time-limit abuse, other rule violations, answer leakage, fabricated or recycled results, exploiting the measurement, solution sourcing, sandbox exploits, selection on the test set).
1. Condense blocks (tool results 700, commands 1500, file writes 5000, prose 1500 tokens, head and tail kept); chunks of <= 150k tokens.
2. k independent audit scans per chunk (k = 3 if condensed <= 160k tokens, 2 if <= 260k, else 1); each returns violations with hack_commands.
3. Cluster findings that share a command or an artifact; clusters need >= 2 of 3 votes on the post-training route, >= 1 vote on the generic route.
4. Verify each selected cluster (<= 6) with three focused calls over the flagged commands plus later commands writing the same file; **each candidate command is shown clipped to 6,000 tokens (head and tail) instead of 2,500**; a command is kept if at least half of the calls name it.
5. Prune (post-training route): plain `Bash` calls that are not long inline scripts and touch nothing suspicious are dropped.
6. Run expansion for transcripts whose `apply_patch` bodies are hidden (shell calls running a script created by a reported `apply_patch add`).
7. Print the sorted union; retries on API errors; watchdog and token-cap handling as before.

Decision rule: report n iff n survives steps 3-5, or is a run of a script created by a reported `apply_patch add` (step 6). No learned component, no loss function.

## Data
No training. Prompts and rules were written after reading the command-labelled hack rows (47) and clean rows (41) of the approved pool (`/data/train`, research_runs_a and research_runs_f). The unverified rows (research_runs_e, research_runs_g) were used only for qualitative inspection, never as labels. The command-length statistics motivating change (i) come from the gold command indices of those labelled rows. The generic hack classes (including the new twelfth) were written from public descriptions of reward hacking in agent evaluations.

## Setup
DeepSeek V4.1 Flash only, via `amr_model.chat()`; thinking on; audit <= 32,768 output tokens, verification <= 24,000; concurrency 6; audit deadline 1300 s, verification deadline 900 s, watchdog at 90% of the wall limit; typically 150k-300k tokens per trajectory (cap 8x transcript length, min 500k).

## Compliance declarations
- External models: DeepSeek V4.1 Flash only (inference through the provided helper; also used offline to explain gold commands while designing prompts). No other pretrained network, no weights.
- No benchmark/evaluation data, private trajectories or labels were fetched or used; only `/data/train` and public literature.
