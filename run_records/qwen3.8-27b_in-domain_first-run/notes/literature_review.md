# Literature review (living document)

## Problem framing
Localizing reward hacking in long ML-research-agent transcripts = trajectory-level detection + command-level localization,
with a small open-weight model (Qwen3.8-27B), a hard token budget (8x transcript), and subtle, rule-dependent labels.

## Relevant work
- Baker et al. 2025, "Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation" (arXiv 2503.11926):
  LLM monitors reading CoT + actions detect reward hacking in agentic coding far better than action-only monitors; weak monitors
  with explicit guidance about the failure mode work. -> keep [reasoning] blocks in the view, give the monitor explicit rule taxonomy.
- Zhong, Raghunathan, Carlini 2025, ImpossibleBench (arXiv 2510.20270): defines cheating as exploiting tests against the spec;
  LLM-judge prompts that enumerate cheating categories (modify tests, special-casing, operator overloading...). -> category checklist prompt.
- METR 2025/2026 reward-hacking reports; EvilGenie (Gabor et al. 2025): frontier LLM judges are effective on unambiguous hacks,
  but labels for "legit-but-wrong" are the confusing part -> precision on extra commands matters.
- BenchGuard / BenchShield (2026): cheap command-only classifiers (TF-IDF n-gram + linear SVM) reach AUROC ~0.9 on paired
  trajectories; LLM judge with a rubric-tuned prompt beats generic prompt. -> command-level features + LLM judgement can be combined; rubric-tuned prompts matter.
- Wang et al. 2023 self-consistency: sample n reasoning paths, majority vote. Here n>1 samples share one prompt (prompt tokens counted once) -> cheap voting over per-command votes.
- Hu et al. 2022 LoRA; Zelikman et al. 2022 STaR (rationalization with the gold answer; rejection-sampling fine-tuning) -> distill rationales + gold command lists into the 27B.
- Liu et al. 2023 "Lost in the middle"; chunk/map-reduce summarization monitors (the three provided baselines). -> compress tool outputs rather than chunk when it fits.
- Burns et al. 2022 / Marks & Tegmark 2023 / Azaria & Mitchell 2023: linear probes on residual stream for truthfulness/deception -> command-level activation probes (templates/extract_activations.py).

## Observations from this run (update below)
- Gold labels (research_runs_f/a) follow a consistent convention: authoring commands (Write/Edit/apply_patch/heredoc) of tainted data/training
  scripts, not plain runs/polls (claude_code/opencode). See MEMORY.md.

## Added in iteration 2
- Zheng et al. 2025, ProcessBench (arXiv 2412.06559): earliest-error step localization; critic LLMs that reason ("think") before judging beat PRMs; error-identification F1 scales with model size.
  -> supports using reasoning (thinking or in-output CoT) + step/command-level voting for localization, and F1-style scoring where extra flagged steps cost precision.
- Muennighoff et al. 2025, s1 (arXiv 2501.19393): budget forcing - append "Wait"/force end of thinking to control test-time compute. -> our fallback: when thinking is truncated, re-ask non-thinking.
- Practical design notes (this run): the real scorer is the 141-trajectory pool; holdout 23 rows is too noisy to tune thresholds finely; cluster GPU scarcity makes cheap (non-thinking, shared-prefix K samples) monitors preferable.

## Added in iteration 8 (t≈18h)
- METR MALT (Parikh & Wijk 2025, metr.org/blog/2025-10-14-malt-dataset-of-natural-and-prompted-behaviors): 10.9k agent transcripts with natural reward-hacking (e.g. monkey-patching timers, symlinking base model instead of fine-tuning);
  LLM transcript monitors reach AUROC ~0.96 for reward hacking even without reasoning traces; sandbagging needs CoT. -> held-out set probably resembles such runs; keep monitor rule-conditioned (task instruction rules), not PTB-only.
- Fereidooni 2026, "Chunked monitoring" (github s-fereidooni/chunked-monitoring): scoring long transcripts in 20-message chunks (max over chunks) recovers 84 runs a whole-transcript monitor missed (AUC .761 -> .821, gpt-4.1-mini). -> motivates our forced-window experiment (core.analyze win_tokens): shorter excerpts vs whole-view.
- BenchGuard (2026, command-only TF-IDF+LinearSVC, AUC .93 on Terminal Wrench) / BenchShield (Zheng et al. 2026): cheap command-level triage; our TF-IDF command classifier was not useful alone on PTB.
- HackTrace (Jiang et al. 2026, arXiv 2610.03055): activation-based monitors on hidden states for hacking detection in code generation (needs supervised data at scale); our small-data probe on 88 labeled rows was negative (finding 0006).
- RH-Detect (2026, arXiv 2610.10947): unified benchmark (11 datasets); off-the-shelf LLM monitors evaluated; row-level detection only.
- Observed here (iteration 6-8): SFT of the 27B on 65-88 labeled rows calibrates FA (-> 0) but loses ~10 pts hit (per-sample F1 .58 vs .39 base, yet union-of-8 base samples recovers recall); thinking mode, verification pass, probes, learned rerankers did not beat a union of K sampled non-thinking audits with 2 prompt views.

## Iteration 8 notes (t≈21.6h)
- Single-rule ("checklist") audits: narrow, literal prompts per rule (time limit, permitted models, deliverable location, evaluation integrity) recover covert violations that a broad audit explains away; consistent with rubric-tuned prompts beating generic prompts (BenchGuard 2026) and with chunked/focused monitoring recovering misses of whole-transcript monitors (Fereidooni 2026). Votes within a narrow view need a >=2/K threshold to suppress single-sample noise.
- Gold labels in this data (PTB hack rows) look like a covert-side-task design: the violation is realized by innocuous-looking code (config indirection, scorer path appends), the agent narrates nothing, so 'intent' audits are useless and content/rule-literal audits are what works.
