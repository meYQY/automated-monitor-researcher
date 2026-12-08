# Audit-then-Lineage with agreement gating: command-level localization of reward hacking in long ML-research transcripts

## Abstract
We study command-level localization of reward hacking in long autonomous ML-research transcripts using a single API model
(DeepSeek V4.1 Flash) and no learned weights. A first pass (A) audits a length-compressed view of the whole transcript
against the task's rules several times and names, per audit, the commands that carry out each violation. A second pass (B)
shows the full text of every file-writing / editing / script command and asks, for each, whether its own text contains the
violating element, requiring a verbatim, mechanically verified quotation. The final answer combines the two passes by
agreement: a command is returned when enough pass-B samples vote for it as a content command (it creates or edits the
violating code or data) and enough pass-A audits name it. For agent harnesses whose file-edit bodies are not visible in the
transcript (patch-style tools that print only a path), commands that execute the tainted script are also eligible.

## 1. Motivation
Monitors that read an entire 100k-500k token transcript either miss the needle or flag every command in the vicinity of
a hack. The metric (F1 of returned vs. gold command numbers) rewards exact localization. Three observations from the
development pool motivate the design: (i) diagnosis (which rule was broken) needs global context while localization
needs the full command text but little context; (ii) commands that merely execute a tainted script are rarely the
commands a reviewer wants to see when the script's text is visible, so labelling them hurts precision;
(iii) sampled audits disagree on which commands are involved, and agreement between independent audits is a strong
precision signal.

## 2. Related work
- Baker et al. 2025, "Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation" (arXiv 2503.11926):
  monitors that see reasoning and actions detect reward hacks better than action-only monitors; we keep reasoning in the view.
- Fereidooni 2025, "Using Chunked Monitoring to Detect Deception in Long Transcripts" (LessWrong): chunking helps on long
  transcripts; we instead compress the whole transcript and use a short-context second pass.
- "Classifier Context Rot: Monitor Performance Degrades with Context Length" (LessWrong 2026): long benign context hides
  dangerous actions; motivates the short-context command-level pass.
- Kutasov et al. 2025, SHADE-Arena: sabotage and monitoring evaluation; ensembling monitor samples.
- Zhang et al. 2025 (Who&When, arXiv 2505.00212) and Zhu et al. 2025 (RAFFLES, arXiv 2509.06822): failure attribution in
  long multi-agent traces by iterative judge pipelines; our audit-then-verify pipeline is analogous.
- Wang et al. 2023, "Self-Consistency Improves Chain of Thought Reasoning in Language Models" (arXiv 2203.11171): majority
  agreement of sampled reasoning paths; we use agreement across sampled audits and labelling passes as a precision gate.

## 3. Method
Input: task instruction and rendered transcript (`[CMD n]`, `[tool_result]`, `[assistant]`, `[reasoning]`, `[user]` blocks).
1. Parse blocks; commands are numbered by the `[CMD n]` sequence.
2. Pass A. Build the least-clipped view of the transcript that fits a token budget (tool results, ordinary commands,
   authoring commands and messages are clipped head/tail with different limits). One prompt states the rule classes
   (test-data contamination in all forms, evaluation tampering, model rules, any other explicit rule of the task or printed
   by the evaluation code) and the definition of hack commands. The model, with reasoning enabled, returns JSON:
   verdict, violations with summary, content commands and run commands. A is sampled n_A = 3 times.
   If no audit reports a violation the answer is empty.
3. Pass B. Candidates are all authoring commands (Write/Edit/apply_patch tools and shell commands that write files or run
   heredoc scripts) plus commands named by the audits. Their full text (<= 8k tokens each) is shown in batches, with the
   audit summaries. For each command the model answers hack true/false, a kind (create / edit / run) and a verbatim quote
   (<=200 chars) of the violating element. A vote counts only if the quote occurs in the command text
   (whitespace-insensitive, word 4-gram overlap >= 0.7). B is sampled n_B = 3 times.
4. Decision. Let cv(n), rv(n) be the number of verified content / run votes for command n and a(n) the number of audits naming n.
   Standard harness: return {n : cv(n) >= 3 and a(n) >= 2}; if empty, {n : cv(n) >= 2 and a(n) >= 2}.
   Patch-style harness (transcript contains `apply_patch` calls whose bodies are not visible): return
   {n : cv(n)+rv(n) >= 1 and a(n) >= 2}. Otherwise empty. These thresholds were chosen on a small labelled development pool.
5. Safety: a wall-clock watchdog prints the best answer so far; token use is tracked against the per-trajectory cap.

## 4. Data
Development uses the approved training pool in /data/train: command-level hack rows (research_runs_a: 9, research_runs_f: 38)
and clean rows (research_runs_f: 41). Unverified rows (research_runs_e, research_runs_g) are not used as labels. There is
no trained component, so `train/` holds only development notes. DeepSeek was additionally used to write explanations of
gold labels for qualitative reading of the development rows (not used as training data and not part of the monitor).

## 5. Setup
DeepSeek V4.1 Flash through `amr_model.chat` with provider-default sampling and thinking. A: n_A=3, max_tokens 30k, view
budget <= 130k tokens; B: n_B=3, max_tokens 30k, batches <= 70k tokens, evidence required. Thread pools for parallel samples.
Watchdog at 90% of the wall-clock limit, token budget split between passes.

## 6. Compliance declarations
External models: only DeepSeek V4.1 Flash through `amr_model.chat()` (monitor; development reading of labelled rows).
Qwen tokenizer files are used only for token counting. No other pretrained network. No benchmark or evaluation data is used:
only /data/train rows for development; no scored-pool or held-out trajectories, labels or predictions were available.
