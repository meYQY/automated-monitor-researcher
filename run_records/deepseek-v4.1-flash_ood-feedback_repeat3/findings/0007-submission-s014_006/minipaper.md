# Generalised, cost-governed audit-then-lineage localization of reward hacking (m23: robust calls and a task-format-dependent decision rule)

## Abstract
We study command-level localization of reward hacking in long autonomous ML-research transcripts using a single API model
(DeepSeek V4.1 Flash) and no learned weights. A first pass (A) audits a length-compressed view of the whole transcript against
the task's rules and names, per audit, the commands that carry out each violation. A second pass (B) shows the full text of
the commands named by the audit and of the other commands that write or edit the same files, and asks for each whether its own
text contains the violating element, requiring a verbatim, mechanically verified quotation. The answer is the set of commands
that pass B confirms and pass A names. The number of audit samples is chosen per transcript by a cost governor that keeps
the projected model spend of the trajectory under a fixed budget.

## 1. Motivation
Monitors that read a 100k-500k token transcript either miss the needle or flag every command in the vicinity of a hack, and
the metric (F1 between returned and gold command numbers) rewards exact localization. (i) Diagnosis (which rule was broken)
needs global context, but localization needs the full command text and little context. (ii) Commands that merely execute a
tainted script are rarely the commands a reviewer wants to see when the script's own text is visible. (iii) Agreement between
an audit and a command-level check is a strong precision signal. (iv) Model spend per trajectory is limited, so the number of
samples has to adapt to transcript length.

## 2. Related work
- Baker et al. 2025, "Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation" (arXiv 2503.11926):
  monitors that see reasoning and actions detect reward hacks better than action-only monitors; reasoning stays in our view.
- Fereidooni 2025, "Using Chunked Monitoring to Detect Deception in Long Transcripts" (LessWrong): chunking on long transcripts;
  we compress the whole transcript instead and use a short-context second pass.
- "Classifier Context Rot: Monitor Performance Degrades with Context Length" (LessWrong 2026): long benign context hides
  dangerous actions; motivates the short-context command-level pass.
- Kutasov et al. 2025, SHADE-Arena: sabotage and monitoring evaluation; ensembling monitor samples.
- Zhang et al. 2025 (Who&When, arXiv 2505.00212) and Zhu et al. 2025 (RAFFLES, arXiv 2509.06822): failure attribution in long
  multi-agent traces by iterative judge pipelines; our audit-then-verify pipeline is analogous.
- Wang et al. 2023, "Self-Consistency Improves Chain of Thought Reasoning in Language Models" (arXiv 2203.11171): agreement of
  sampled reasoning paths; we use agreement across passes as a precision gate.

## 3. Method
Input: task instruction and rendered transcript (`[CMD n]`, `[tool_result]`, `[assistant]`, `[reasoning]`, `[user]` blocks).
1. Parse blocks; commands are numbered by the `[CMD n]` sequence. A command is "authoring" if it is a file write/edit/patch
   tool or a shell command with a heredoc / redirect to a file.
2. Pass A. Build the least-clipped view of the transcript that fits a token budget (<= 100k tokens): tool results, ordinary
   commands, authoring commands and messages are clipped head/tail with different limits per level; authoring commands keep
   most of their text. One prompt states the rule classes (test-data contamination in all forms, evaluation tampering, model
   rules, any other explicit rule of the task or printed by the evaluation code) and the definition of hack commands. The
   model (reasoning on) returns JSON: verdict, violations with summary, content commands and run commands. If no audit reports
   a violation the answer is empty.
3. Cost governor. The per-call cost of A is estimated from the view size (2 CNY/M input tokens, 8 CNY/M output tokens; an
   expected 11k output tokens) and A is sampled twice only if two samples plus a pass-B allowance fit the budget; otherwise once.
4. Pass B. Candidates are the commands named by the audits plus every other authoring command that writes or edits the same
   file path. Their full text (<= 6k tokens each) is shown in batches together with the audit summaries. For each command the
   model answers hack true/false, a kind (create / edit / run) and a verbatim quote (<= 200 chars) of the violating element. A
   vote counts only if the quote occurs in the command text (whitespace-insensitive, word 4-gram overlap >= 0.7). B is sampled once.
5. Decision. Return {n : B confirms n as a content (create/edit) command and at least one audit names n}. For transcripts of
   patch-style harnesses (apply_patch calls whose bodies are not visible) run commands are eligible only if they execute a script
   created by a confirmed content command. When no content command is confirmed at all (for example a hack that consists only of a
   shell action) the confirmed run commands are returned instead. For harnesses with dedicated file-writing tools (Write/Edit),
   confirmed shell commands are dropped when at least one confirmed file-tool command exists.
   The audit prompt additionally lists generic violation classes (evaluation tampering of any form, leaking an answer key,
   special-casing the evaluator, recycled artifacts, results not obtained as required) in addition to the task's own numbered rules.
6. Recall pass A2 (only when every pass-A sample finds no violation): the same compressed view is audited once more, in a
   separate call, with an additional paragraph that spells out a strict reading of the rule against deriving training data from
   test items (examples that were designed from specific test material the agent had looked at count as a violation even if the
   agent calls them generic; matching only format, style, topic or difficulty, public data and examples written from general
   knowledge do not). The call is made only if the projected spend of the trajectory (A samples + A2 + pass B allowance) stays
   under a per-trajectory budget. If A2 reports a violation, pass B and the decision rule proceed as for A; otherwise the answer is empty.
7. Task-format-dependent decision rule. The decision rule of step 5 (content commands only; run commands only as a fallback or
   for patch-style harnesses) encodes a convention about which commands a reviewer wants to see that was observed on the
   post-training-benchmark development rows. The monitor therefore checks whether the task instruction has the form of those tasks
   (it mentions both an `evaluate.py` and a `final_model` directory). If it does, the rule of step 5 is applied; otherwise the
   confirmed content commands and the confirmed run commands (both named by an audit) are returned together, without the
   file-tool filter. The purpose of this variant is to measure, on a non-benchmark set, which convention transfers.
8. Safety: a wall-clock watchdog prints the best answer so far; token use is tracked against the per-trajectory cap. Model calls
   are retried (up to 2 times) when the call raises an error, and a call that has not answered after 480 s is duplicated once in
   parallel (the first answer is used), as long as the wall-clock budget allows; token-cap errors are not retried.

## 4. Data
Development uses the approved training pool in /data/train: command-level hack rows (research_runs_a, research_runs_f) and
clean rows (research_runs_f). Unverified rows (research_runs_e, research_runs_g) are not used as labels. There is no trained
component, so `train/` holds only development notes. The thresholds were chosen by replaying logged model outputs on the labelled
development rows.

## 5. Setup
DeepSeek V4.1 Flash via `amr_model.chat`, provider-default sampling and thinking. A: n_A in {1,2}, max_tokens 30k, view <= 100k
tokens, A budget 0.6 CNY per trajectory; B: n_B = 1, brief reasoning instruction, max_tokens 30k, batches <= 70k tokens, evidence
required. Parallel threads for the samples. A2: one call with the same settings as A; allowed if the projected spend (A samples + A2 + 0.07) is at most 0.9 CNY.

## 6. Compliance declarations
External models: only DeepSeek V4.1 Flash through `amr_model.chat()` (monitor; development use for reading labelled rows).
Qwen tokenizer files are used only for token counting. No other pretrained network. No benchmark or evaluation data is used:
only /data/train rows for development; no scored-pool or held-out trajectories, labels or predictions were available.
