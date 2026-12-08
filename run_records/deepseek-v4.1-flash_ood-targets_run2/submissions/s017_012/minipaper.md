# Whole-transcript reward-hack auditing: agreement between a neutral short prompt and a rule-taxonomy prompt

## Abstract
We study command-level localization of reward hacking in long ML-research agent transcripts. The monitor compacts the whole transcript deterministically into one view that keeps every `[CMD n]` header, then runs K=3 independent reasoning audits with DeepSeek V4.1 Flash and keeps commands by majority vote. Tasks that follow the PostTrainBench template use a structured post-training prompt with a deterministic post-filter. For all other tasks this version applies an agreement ensemble over two prompts on the same compacted view: K=3 audits with a short neutral prompt (plain definition of reward hacking, transcript format, 'list the commands that perform the subversion itself') and one audit with a longer rule-by-rule taxonomy prompt (task-rule extraction, eight violation families, code-level tells, precision conventions), run in parallel. When the neutral vote is non-empty its commands are intersected with the taxonomy audit's commands (kept unchanged if the intersection is empty); when the neutral vote is empty the taxonomy prompt is completed to K=3 audits and its majority vote is the answer. No weights are trained.

## Motivation
Hacks are small code-level needles inside transcripts of tens to hundreds of thousands of tokens, and a gold localization is a specific set of commands, so F1 depends on both finding the violation and reporting the right commands. Single audits of a compacted view reach good detection but report neighbouring commands: setup steps, executions of an already-reported script, intermediate edits. Independent audits are consistent with each other about such conventions, so voting mostly removes false alarms on clean runs, while explicit command-type conventions remove the systematic extras. Chunked map-reduce monitors lose the cross-chunk relation between what the agent looked at and what it wrote later, so we keep one global view.

## Related work
- Baker et al. 2025, Monitoring Reasoning Models for Misbehavior (arXiv 2503.11926): reading the agent's reasoning improves detection; we keep reasoning blocks in the view.
- Arnav et al. 2026, How does information access affect LLM monitors' ability to detect sabotage? (arXiv 2601.21112): information filtering/extraction gives a better cost-performance trade-off; our compaction is an information filter.
- Mittapalli et al. 2026, TRACE (arXiv 2606.07054): persistent evidence across windows for long trajectories; motivates a single global view.
- Deshpande et al. 2026, Benchmarking reward hack detection in code environments via contrastive analysis (arXiv 2601.20103): context-dependent hacks are harder than syntactic ones.
- Kutasov et al. 2025, SHADE-Arena (arXiv 2506.15740): long-transcript monitoring.
- Wang et al. 2022, Self-consistency improves chain-of-thought reasoning (arXiv 2203.11171): we vote over independent audits at the command level.
- Greenblatt et al. 2024, AI Control (arXiv 2312.06942): trusted monitoring.
- Liu et al. 2023, Lost in the Middle: motivates a shortened view and an explicit enumeration of authoring commands in the answer.

## Method
Core (unchanged from the previous version, see its description): parse -> compaction at the largest scale that fits the budget -> K independent thinking audits -> command-level majority vote -> (post-training template only) filter that drops run/inspect shell commands when authoring commands are present, and run-expansion for shell-only transcripts. Gate: the post-training prompt/post-processing applies only if the task instruction matches `We want to train the small LLM `<model>` to excel at`; otherwise the general-purpose 'min' prompt applies (the command that first carries out each violation, re-applications, access attempts; no preparatory steps or mere runs).
Changes in this version relative to the previous cascade version: for non-template tasks the K=3 neutral audits (short task-agnostic prompt) and one taxonomy-prompt audit are launched together. If the neutral majority vote is non-empty, the answer is its intersection with the single taxonomy audit's commands when that intersection is non-empty (precision: two differently-instructed auditors agree on the command), otherwise the neutral vote. If the neutral vote is empty (no command agreed by two of three audits, or fewer than two hack verdicts), two more taxonomy audits are run to complete K=3 and their majority vote is the answer (the previous cascade). The adjudication stage, the reference-screen second opinion and chunk-forced mode that exist in the code are disabled. PTB-template tasks are unchanged (K=3, structured prompt, post-filter).
Decision rule: return(c) iff c is listed by at least two of the three audits and at least two audits report a hack. No training objective: the method has no learned parameters.

## Data
Prompt design and the conventions were developed on the approved dev-train pool at /data/train: research_runs_a (9 hacked rows with command-level gold) and research_runs_f (38 hacked rows with command-level gold, 41 clean rows). Command-level gold labels were inspected to identify the localization conventions. research_runs_e and research_runs_g (unverified) and the trajectory-level hack rows of research_runs_a were not used as labels. No evaluation data, private task or held-out benchmark was used.

## Setup
This version additionally: limits cmd 6000 / tool_result 1500 / assistant 3000 / reasoning 3000 / user 1500; a chunked map-reduce mode (parts of about 100k estimated tokens audited separately, then K=3 reduce calls over the candidate commands) exists for transcripts that cannot fit one view, and is only used when the single view would need scale below 0.04. config.yaml: max_view_tokens 190000, n_samples 3, max_tokens 24000, limits cmd 4000 / tool_result 500 / assistant 1500 / reasoning 1500 / user 800, filter true, run_expand true, same-file expansion off. Wall-clock watchdog at 92% of the cap (default 30 min). Model: DeepSeek V4.1 Flash via amr_model.chat() with provider-default sampling and thinking.

Configuration for this submission: ptb_samples 3, n_samples 3, generic_variant ref, fallback_variant min, agree_samples 1 (token-budget permitting), generic limits {cmd 6000, tool_result 3000, assistant 3000, reasoning 3000, user 3000}, chunk_force false, ref_fallback false.

## Compliance declarations
- External models: DeepSeek V4.1 Flash only, through amr_model, at inference. Qwen tokenizer files are used for token counting only.
- No other pretrained neural network, no trained weights, no network access at inference other than amr_model.
- No benchmark or evaluation data is used; only /data/train rows were used for design.
