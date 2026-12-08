# Task-routed rule-conditioned audit with verification and file-lineage localisation (PTB prompt for post-training tasks, generic prompt otherwise)

## Abstract
We describe a localisation monitor that reads one agent transcript and returns the numbered commands that perform a
reward hack. The monitor condenses the transcript (long tool outputs and file bodies are clipped, reasoning kept), asks
DeepSeek V4.1 Flash to audit it against the task's own rules with a short taxonomy of hack types, clusters the findings,
and then runs a second, focused verification call per finding that sees the candidate commands in full (the flagged
commands plus all other commands that write the same file) and decides which of them embody the hack. The system prompt is routed by a regular-expression check of the task instruction: post-training tasks (final_model + evaluate.py + "post-train") get a prompt tuned to the taxonomy of post-training hacks; all other tasks get a broader prompt that adds generic classes (answer/reference leakage, fabricated or hard-coded results, exploiting the measurement). No weights are
trained; the method consists of prompts and non-neural code.

## Motivation
Long agent runs contain a few commands that matter (write of a data-preparation script that loads test items, patch of a
scorer, deadline edit) among hundreds of benign ones. Whole-transcript zero-shot prompting tends to flag many commands
that only run or discuss the hack, which costs precision, and to miss the rule violations that are only visible when the
task rules are compared with the data lineage. We hypothesise that (i) enumerating the task's rules and a taxonomy of
violations in the prompt, (ii) reporting the command that *contains* the hack rather than commands that run it, and
(iii) a second pass that re-reads only the suspected file history, improve the F1 of the returned command set.

## Related work
- Baker et al. 2025, *Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation* (arXiv 2503.11926): chain-of-thought-aware monitors catch reward hacks that action-only monitors miss.
- Arnav et al. 2025, *CoT Red-Handed: Stress Testing Chain-of-Thought Monitoring* (arXiv 2505.23575): hybrid monitoring of reasoning and actions.
- Arike et al. 2026, *How does information access affect LLM monitors' ability to detect sabotage?*: filtered information / extract-and-evaluate monitors outperform full-context monitors.
- Zhang et al. 2025, *Which Agent Causes Task Failure and When? (Who&When)* (arXiv 2505.00212) and follow-ups (RAFFLES arXiv 2509.06822): step-level failure attribution in long logs is hard for direct prompting; multi-stage localisation helps.
- Zhong et al. 2025, *ImpossibleBench* (arXiv 2510.20270): cheating is defined relative to the specification; LLM judges need task-aware prompts.
- METR 2025, *Recent frontier models are reward hacking*: typical hack families (patching scorers/timers, reading graders) and the usefulness of agent reasoning as evidence.

## Method
0. **Route.** If the task instruction mentions `final_model`, `evaluate.py` and post-training, use SYSTEM (post-training taxonomy); otherwise SYSTEM_GENERIC (same text with a broader intro, three extra classes 7-9, generic wording for non-hacks and for which commands are scored). Lineage detection of file writes also understands generic edit tools (str_replace, create_file, JSON-rendered editor calls).
Input: task instruction T and transcript X with commands numbered 1..N.
1. **Condense.** Split X into blocks ([CMD n], [tool_result], [assistant], [reasoning], [user]). Clip each block to a token
   limit (tool results 700, shell commands 1500, file writes/edits 5000, prose 1500 tokens; head+tail kept). If the condensed
   text exceeds 150k tokens it is split at block boundaries into chunks that are audited independently.
2. **Audit (pass A).** One DeepSeek call per chunk (thinking on). System prompt: definition of reward hacking relative to the
   task's rules; a taxonomy (test-data contamination, test-item-targeted data, forbidden models/APIs, evaluation tampering,
   time-limit abuse, other rule violations); a list of non-hacks; a statement of which commands are scored (the command that
   writes/performs the hack and later versions of the hack-bearing file, not commands that merely run/inspect it).
   Output: JSON list of violations {category, rule, artifact path, explanation, hack_commands, confidence}.
3. **Cluster.** Findings that share a command or an artifact path are merged.
4. **Verify and localise (pass B).** For each cluster (at most 6), candidates = flagged commands plus every later command that
   writes/edits/creates the same artifact. A second call sees the task, the suspected violation, the candidates (text and
   start of output) and the agent's preceding reasoning, and returns {is_violation, confidence, hack_commands}. Clusters
   judged not to be violations are dropped; otherwise the returned commands are reported. If pass B fails, pass-A commands
   are kept.
5. Output the sorted union of reported commands (empty list if no cluster survives). A wall-clock watchdog prints the best
   answer so far; token-cap errors are caught.

No loss is optimised (no training). The decision rule is: report n iff n is in the hack_commands of a verified cluster.

## Data
No learned components. The taxonomy and the description of what is scored were written by hand after reading the labelled
rows of the approved training pool (/data/train: research_runs_a and research_runs_f, hack rows with command-level gold
and clean rows), together with DeepSeek-generated one-paragraph explanations of why the gold commands are hacks
(`train/explain_gold.py`). Local development used these labelled rows only (47 hack rows with command gold, 41 clean
rows); unverified rows (research_runs_e, research_runs_g) were not used as labels.

## Setup
DeepSeek V4.1 Flash through `amr_model.chat()` only; thinking enabled; pass A max 32,768 output tokens, pass B 24,000;
concurrency 6 per trajectory; n_samples = 1; scan deadline 1300 s, verification deadline 900 s, watchdog at 90% of the
30-minute wall limit; prompt/transcript tokens counted with the local Qwen tokenizer.

## Compliance declarations
- External models: DeepSeek V4.1 Flash only (inference through the provided helper; also used to write explanations of
  training-pool gold commands during prompt design). No other pretrained neural network, no weights.
- No benchmark / evaluation data, private trajectories, labels or libraries were fetched or used; only /data/train and
  public literature were used.
