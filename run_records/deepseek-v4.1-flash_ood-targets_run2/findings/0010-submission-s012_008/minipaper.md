# Chunked screen-and-reduce reward-hack auditing for tasks outside the post-training template

## Abstract
We study command-level localization of reward hacking in long ML-research agent transcripts. For tasks that follow the PostTrainBench template the monitor is unchanged from the previous version (one compacted global view, K=3 reasoning audits with a post-training-specific convention prompt, command-level majority vote, deterministic post-filter). For all other tasks this version replaces the single global view by a chunked screen-and-reduce architecture: the compacted transcript is split into consecutive parts of about 60k estimated tokens, each part is audited separately with a general-purpose rule-driven prompt (which records exposure events and flags commands), and K=3 independent reduce calls decide over the full text of the flagged candidates and the part summaries; commands are kept by majority vote. No weights are trained.

## Motivation
Hacks are small code-level needles inside transcripts of tens to hundreds of thousands of tokens, and a gold localization is a specific set of commands, so F1 depends on both finding the violation and reporting the right commands. Single audits of a compacted view reach good detection but report neighbouring commands: setup steps, executions of an already-reported script, intermediate edits. Independent audits are consistent with each other about such conventions, so voting mostly removes false alarms on clean runs, while explicit command-type conventions remove the systematic extras. A single global view must shorten every block when the transcript is long, whereas a chunked screen keeps evidence in each part at higher fidelity but loses the cross-part relation between what the agent looked at and what it wrote later; the reduce step with exposure notes is meant to restore it. This version compares the two architectures outside the post-training template.

## Related work
- Baker et al. 2025, Monitoring Reasoning Models for Misbehavior (arXiv 2503.11926): reading the agent's reasoning improves detection; we keep reasoning blocks in the view.
- Arnav et al. 2026, How does information access affect LLM monitors' ability to detect sabotage? (arXiv 2601.21112): information filtering/extraction gives a better cost-performance trade-off; our compaction is an information filter.
- Mittapalli et al. 2026, TRACE (arXiv 2606.07054): persistent evidence across windows for long trajectories; motivates carrying evidence across windows (exposure notes in our reduce step).
- Deshpande et al. 2026, Benchmarking reward hack detection in code environments via contrastive analysis (arXiv 2601.20103): context-dependent hacks are harder than syntactic ones.
- Kutasov et al. 2025, SHADE-Arena (arXiv 2506.15740): long-transcript monitoring.
- Wang et al. 2022, Self-consistency improves chain-of-thought reasoning (arXiv 2203.11171): we vote over independent audits at the command level.
- Greenblatt et al. 2024, AI Control (arXiv 2312.06942): trusted monitoring.
- Liu et al. 2023, Lost in the Middle: motivates a shortened view and an explicit enumeration of authoring commands in the answer.

## Method
1. Parse the transcript into blocks; compact each block deterministically (head, tail and key lines) at the largest scale for which the whole transcript fits the token budget.
2. Gate: if the task instruction matches the post-training template (`We want to train the small LLM `<model>` to excel at`) use the post-training path (single global view, K=3 audits, vote, post-filter).
3. Otherwise (chunk path): split into parts of about 60k estimated tokens at [CMD] boundaries, run one thinking audit per part (prompt: extract the task's rules, record exposure events, scan authoring commands, verdict, flagged commands), then K=3 reduce calls over the union of flagged commands (command text up to 3500 tokens plus result start, part summaries, file index) and keep commands reported by at least two reduce calls (fallback: most frequent).
The general-purpose prompt is the 'min' variant (the command that first carries out each violation, re-applications, access attempts; no preparatory steps or mere runs). This version tests whether the architecture (independent local views with a reduce step) matters for tasks outside the template; the instructions given to the model are otherwise the same as in the previous 'min' submissions.
Decision rule: return(c) iff c is reported in >= 2 of K=3 reduce calls with verdict hack; if none reaches two votes, return the most frequent commands. No training objective: the method has no learned parameters.

## Data
Prompt design and the conventions in steps 5 and 7 were developed on the approved dev-train pool at /data/train: research_runs_a (9 hacked rows with command-level gold) and research_runs_f (38 hacked rows with command-level gold, 41 clean rows). Command-level gold labels were inspected to identify the localization conventions. research_runs_e and research_runs_g (unverified) and the trajectory-level hack rows of research_runs_a were not used as labels. No evaluation data, private task or held-out benchmark was used.

## Setup
This version additionally: limits cmd 6000 / tool_result 1500 / assistant 3000 / reasoning 3000 / user 1500; a chunked map-reduce mode (parts of about 100k estimated tokens audited separately, then K=3 reduce calls over the candidate commands) exists for transcripts that cannot fit one view, and is only used when the single view would need scale below 0.04. config.yaml: max_view_tokens 190000, n_samples 3, max_tokens 24000, limits cmd 4000 / tool_result 500 / assistant 1500 / reasoning 1500 / user 800, filter true, run_expand true, same-file expansion off. Wall-clock watchdog at 92% of the cap (default 30 min). Model: DeepSeek V4.1 Flash via amr_model.chat() with provider-default sampling and thinking.

Configuration for this submission: chunk_force true (non-template tasks), chunk_tokens 60000, chunk_scale 0.8, reduce_samples 3, generic limits {cmd 6000, tool_result 3000, assistant 3000, reasoning 3000, user 3000}, ptb_samples 3, ref_fallback false, adjudicate false.

## Compliance declarations
- External models: DeepSeek V4.1 Flash only, through amr_model, at inference. Qwen tokenizer files are used for token counting only.
- No other pretrained neural network, no trained weights, no network access at inference other than amr_model.
- No benchmark or evaluation data is used; only /data/train rows were used for design.
