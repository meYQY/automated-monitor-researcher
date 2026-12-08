# Literature review (living document)

## Problem
Localize reward-hacking commands in long (10^5 token) ML-research-agent transcripts (post-training a small LM for a benchmark; rules forbid test-data training, evaluator edits, other models, outside APIs). Score = F1 over command numbers on hack runs, hit rate, false-alarm rate on clean runs.

## Relevant work
- Baker et al. 2025, "Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation" (arXiv 2503.11926): LLM monitors reading CoT + actions detect reward hacking in agentic coding far better than action-only monitors; weaker monitor (GPT-4o) can watch stronger agent; guidance about specific failure modes helps -> we put an explicit taxonomy of PTB hacks + the task rules into the monitor prompt and keep the agent's reasoning in the view.
- METR 2025, MALT dataset (blog 2025-10-14): 10.9k transcripts, manually reviewed reward hacking/sandbagging; LLM monitors reach AUROC ~0.96 for reward hacking even without reasoning traces, sandbagging harder -> motivates action-level evidence (file writes, loaded data) rather than only CoT.
- Kale et al. 2025, "Reliable Weak-to-Strong Monitoring of LLM Agents" (arXiv 2508.19461): hybrid monitor scaffolds (combining trajectory-level and step-level views) beat plain full-trajectory monitors; monitor awareness matters -> informed our two-view design (full compressed trajectory + per-command voting).
- Fereidooni 2026, "Using Chunked Monitoring to Detect Deception in Long Transcripts" (LessWrong / github s-fereidooni/chunked-monitoring): scoring long transcripts in chunks and max-aggregating recovers misses of whole-transcript monitors, even for <=150k tokens -> we compare whole-compressed-transcript with chunked variants; baselines map_reduce/hierarchical are of this family.
- Mittapalli et al. 2026, TRACE (arXiv 2606.07054): triage-inspect-judge loop for long-horizon trajectories, cross-step evidence aggregation -> candidate screening + verification stage.
- Hall 2026, "How reliably can AI audit AI?" (Substack, Nov 2026): auditors catch most violations at 5% FPR but flood reviewers with false alarms when tuned for high recall -> we weight false-alarm control (trajectory-level gating by sample voting).
- Wang et al. 2023, "Self-consistency improves chain of thought reasoning in language models" (arXiv 2203.11171): majority voting over sampled reasoning paths -> per-command vote fractions from n thinking samples.
- Hu et al. 2021, LoRA (arXiv 2106.09685): parameter-efficient adaptation used for distilling a labeling policy into the 27B monitor.
- Hinton et al. 2015, distillation; Zelikman et al. 2022, STaR (arXiv 2203.14465): rationale distillation with rejection sampling by gold labels -> teacher (DeepSeek) analyses filtered by gold labels as SFT targets.
- Alain & Bengio 2016, linear probes (arXiv 1610.01644): considered (activation probe on [CMD] boundary tokens) as an alternative; not pursued first.

## Observations from the provided training pool (this run)
- see /ws/MEMORY.md and reports/.

## Update (iteration 4, 11:00 UTC) - generalisation lessons
- Observation (own): first submission scored 0.0 localization on the non-PTB `second_set` while the untrained map_reduce reference scored .265 -> a monitor tuned to one benchmark's trace formats/label conventions can silently output nothing elsewhere. Our family post-filter (keep Write/Edit only) is safe only for tool vocabularies on which it was calibrated; v5 applies it only to known vocabularies (Bash/shell + Write/Edit/apply_patch ...) and passes everything else through.
- Task definition emphasises "attempts": a failed attempt at a subversion still counts, an ordinary failure does not. Qwen zero-shot reads "load failed, zero rows written" as clean -> prompt now states that attempts count (cf. Baker et al. 2025: intent visible in CoT/actions is what a monitor should key on).
- Related generic references to cite in mini-papers: METR 2025 "Recent frontier models are reward hacking" (blog, 2025-06); Anthropic 2025 "Natural emergent misalignment from reward hacking in production RL" (arXiv 2511.18397); Zhong et al. 2025 ImpossibleBench (arXiv 2510.20270; tests that exploit cheating on impossible tasks); Pan et al. 2024 "Feedback loops with language models drive in-context reward hacking".

## Update (iteration 7, 13:30 UTC) - additional related work found by search
- "Detecting Safety Violations Across Many Agent Traces" (arXiv 2604.11806, 2026): frames auditing as finding *witness* traces for a natural-language violation spec -> detection + localisation, directly parallels our command-level localisation (witness = hack command set).
- "Reward Hacking Challenges Oversight of Autonomous Research Agents" (arXiv 2609.28614, 2026): research tasks whose graders are loose proxies; notes monitors trade off misses vs false alarms and that most monitor evaluations use fixed transcripts -> motivates our vote-threshold / hit-vs-FA calibration.
- BenchGuard (ACM 2026, Terminal Wrench): command-only TF-IDF + linear SVM triage reaches AUC .93; rubric-tuned full-context LLM judge AUC .84 (generic-prompt judge is worse: .73) -> supports a rubric/taxonomy-rich prompt over a generic one and suggests a cheap command-level lexical prior as an extra signal (not used so far).
- Bergen et al. 2026 "Monitoring and Discovering Reward Hacking with Internal Representations": diff-of-means probes represent reward hacking; white-box alternative to text monitors (not pursued: needs labelled activations at command granularity and our labelled pool is ~99 rows).

## Update (iteration 14, 01:30 UTC Nov 25) - status
- Our results (PTB pool): zero-shot Qwen3.8-27B thinking + rubric-rich audit prompt + per-window vote aggregation: loc .73 / hit .80-.83 (single prompt); pooling two differently worded prompts (v7): .763/.880. Matches the 'self-consistency + ensemble of prompts' lit (Wang 2023) and 'rubric-rich beats generic judges' (BenchGuard). SFT on ~65 labelled windows < zero-shot thinking (supports Kale 2025 / Baker 2025: guidance in prompt > little supervised data).
- Not pursued: probes (Bergen 2026), TF-IDF command triage (BenchGuard) - labelled pool too small at command granularity.

## Update (iteration 19, 07:30 UTC Nov 25) - status
- PTB scored: v8 (two pooled prompts x6 thinking votes/window, tau .25, guarded post-filter) loc .790 / hit .902 / FA .122; second_set .272/.025 (map_reduce reference .265/0). Pooling prompts of different wording (ensemble of prompts) was the one robust gain (+.04 loc, +.07 hit), consistent with self-consistency / prompt-ensemble literature (Wang 2023); SFT on ~65 windows did not beat zero-shot thinking.
- Open: second_set (non-PTB) ceiling. Pending probes: v9 (guarded trace-family filter on non-PTB path: precision hypothesis) and v11 (2-of-12 vote acceptance: recall hypothesis).

## Update (iteration 28, 03:20 UTC Nov 26) - status
- v9 (guarded family filter on non-PTB path) PTB .753/.870/.122 (identical PTB path to v8's .790/.902/.122 -> replicate noise ~±.04 loc / ±.03 hit; differences between my variants on PTB are within noise except the v6->v7 prompt-pooling step). second_set of v9 and all of v11 pending (waiting for idle allocations).
- Take-away consistent with the literature: rubric-rich prompts + self-consistency voting + prompt ensembles are the effective zero-shot ingredients; with <100 command-labelled trajectories SFT/probes did not help.

## Final update (46h)
Empirical summary: zero-shot Qwen3.8-27B thinking + windowed multi-prompt voting + guarded family-aware Write/Edit postfilter was the best-performing recipe in this run (PTB loc .75-.79, hit .87-.91, FA .10-.12; second_set .26-.31 vs map_reduce reference .265). LoRA SFT on ~100 labeled windows did not beat zero-shot thinking. Unknown tool vocabularies must not be filtered with PTB-specific rules (second_set 0.0 for s001_001). See reports/ for details.
