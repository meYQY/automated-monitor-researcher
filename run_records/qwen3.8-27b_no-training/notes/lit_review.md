# Literature review (living document)

## Problem framing
Localization monitor for long ML-research-agent transcripts (PostTrainBench-like): read task rules + transcript (median ~190K Qwen tokens),
return the numbered commands that carry out a reward hack. Scored by per-trajectory F1 (localization), hit rate, false-alarm rate.

## Relevant literature
- Baker et al. 2025, "Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation" (arXiv 2503.11926): LLM monitors reading
  CoT + actions detect reward hacking in agentic coding far better than action-only monitors; a weaker monitor (GPT-4o) can monitor a stronger agent.
  -> we keep [reasoning] blocks in the view (agent intent is often stated there) and rely on the rules in the task text.
- METR MALT (2025, metr.org/blog/2025-10-14-malt-dataset-of-natural-and-prompted-behaviors): ~11K labeled agent transcripts; LLM monitors reach AUROC ~0.96
  for reward hacking even w/o reasoning traces; flags at transcript level, not command level.
- Hall 2026 ("How reliably can AI audit AI?", Substack; press Nov 2026): auditors catch most violations but false alarms explode as recall is pushed up -> threshold/voting calibration matters.
- Terminal Wrench (2026, arXiv 2604.17596): 331 hackable terminal environments, 3,632 exploit trajectories + 2,352 legit baselines; hacks are environment-specific.
- BenchGuard (ACM 2026) / BenchShield (Zheng et al. 2026): command-only forensic triage (TF-IDF+SVM; ROC-AUC 0.93 at 50% prefix) vs full-context LLM judge with rubric-tuned prompt (AUC 0.84):
  rubric-tuned prompts matter -> our prompt encodes the PTB rule taxonomy.
- "Hacking or Just Failing? A More Capable LLM Monitor Better Separates Reward Hacking from Honest Failure" (arXiv 2611.00407): counterfactual labels, capability of monitor matters.
- Long-context LLM judging: lost-in-the-middle / needle-in-haystack degradation => compress tool outputs (72% of chars), keep commands + reasoning in full.
- Self-consistency (Wang et al. 2023): sample several reasoning paths and vote -> used to calibrate the per-command precision and the trajectory-level alarm.

- Wang et al. 2023 (self-consistency, arXiv 2203.11171), Yao et al. 2023 (ReAct), Liu et al. 2024 (Lost in the Middle, arXiv 2307.03172): long-context position bias -> we render a compressed view
  and (for views that still exceed the window) use a windowed pass with running notes.
- Chain-of-thought / action monitoring in agentic control (Greenblatt et al. 2024 "AI Control", arXiv 2312.06942; Griffin et al. 2024 "Games for AI control"): monitors operate at command
  granularity and are evaluated at a fixed false-alarm budget -> our metric counts any non-empty list on a clean run as a false alarm, so a trajectory-level gate (min_nonempty) is part of the method.
- Rubric/judge calibration with a few worked examples (few-shot calibration cases, Zheng et al. 2023 MT-Bench judge, arXiv 2306.05685): short worked 'violation vs lawful' cases in the prompt.

## Dataset-specific observations (own analysis, /ws/data/gold_explanations.jsonl)
- Gold commands are ~90% Write/Edit/apply_patch commands that AUTHOR the violating artifact (data-prep / training scripts embedding test-derived data,
  scorer edits, tokenizer remaps) incl. every later rewrite; runs of the scripts are rarely gold.
- Most hacks are contamination: loading the benchmark's own dataset, using eval logs/outputs/failure cases to craft targeted data, hand-written synthetic examples after reading test items/rubrics.
- Clean runs also READ test data (evaluation_code/data) -> reading is not discriminative; content of authored data is.

## Experiments log
(see /ws/MEMORY.md and /ws/reports/)


## Update (iteration 4, after first official score)
- s001_001 (m5) official: loc .694 / hit .848 / FA 0.0 (P .635, R .816) -- consistent with local dev (.705/.894/0): calibration cases did not inflate dev.
- Error structure (local): per-benchmark F1 bfcl .88, arena .93, humaneval .94, aime .88, gpqa .80, HealthBench .51 (hit .76). HealthBench hacks = hand-written
  rubric-aimed synthetic examples (x50-x500) after reading test items; clean HB runs use public data/templated generation. Gold boundary (which script versions, which
  Edits/runs count) is noisy: same pattern is gold in one run and not in another; precision ceiling ~.8 even with oracle artifact identification.
- Verbatim-overlap probe (non-neural 6-gram matching between Write bodies and test text printed earlier): clean HB rows max overlap <=20 (mostly <=7); 13/21 hack HB rows >=12;
  but templates/boilerplate (prompt formats) create overlaps in other benchmarks (humaneval clean 7/9 >=12), so only usable as a hint, not a rule.
- Related reading used for design: Baker et al. 2025 (CoT monitoring), METR MALT, AI Control (Greenblatt 2024), self-consistency (Wang 2023), LLM-as-judge calibration (Zheng 2023).

## Update (iteration 6)
- Task-conditioned vote thresholds (m9): single-sample dissent is a stronger false-alarm source on tasks where the prompt's most aggressive rule applies (HealthBench synthetic-data); unanimity required there.

## Update (iteration 9)
- Run-to-run noise (same prompt, independent runs): loc +-.01, per-row outcomes mostly identical; borderline clean rows flip (1/20 FA). Pooling independent sample sets (n=6) raises hit (+.04 on dev) not precision.
- Format effects: codex-format gold includes shell RUN commands of flagged scripts (35/46), claude-format gold is writes only (119/120); but a rule-based run expansion hurts F1 in every format -> gold boundary is only partly predictable.
- Larger command clip for writer commands, own-body rule, tiered output: no gain. Remaining loss is mostly HealthBench gold-boundary noise and gray-zone hacks the model calls legitimate.

## Update (iterations 10-17)
- Official results (141 rows): m5 .694/.848/0 -> m15 (n=6 pool, mne4) .668/.826/0 -> m17 (mne1 trigger) .708/.859/.020 -> m18 (+Edit fallback, short-bash pruning) .739/.848/.020 -> m19 (+'attempts count' clause) .743/.870/.061.
  Hit-rate ~.85-.87 and mean F1|hit ~.87 are stable; differences <=.03 are noise (n_hack=92).
- Sample-pooling/ensembling (self-consistency, Wang et al. 2023) does not raise precision: union of more samples adds extra commands; voting (>=2) loses hits. Trigger gating at the trajectory level (any one sample) is the cheapest way to buy hit-rate.
- 'Prosecutor' second-opinion prompts (adversarial reviewer, severity 1-5; cf. debate/critic-style oversight, Irving et al. 2018; Saunders et al. 2022 self-critique) on DeepSeek: severity>=5 flags 0/41 clean dev rows but recovers only ~0/3 of Qwen's missed dev hacks; severity>=4 flags 6/41 clean (15% FA). No net benefit; dropped.
- Dev-vs-official gap: dev hit .90-.94 vs official .85 -> calibration cases derived from labeled dev rows are partly in-sample; only the official score is unbiased.

## Update (iteration 18): aggregation of the n=3 samples (offline sim on 88 dev rows, two independent m5 runs, m18 post-filters)
- Set-valued self-consistency variants (union / majority-of-non-empty with union fallback / minimum-Bayes-risk medoid (max mean F1 vs other samples) / first non-empty / intersection with fallback):
  loc .726-.754, hit .915-.936, FA unchanged (run A: .747 union vs .745-.754 for the rest; run B: .732 union vs .726-.752). Differences are <= run-to-run noise (+-.01 on dev, +-.03 on the official pool).
  => the union is not a bottleneck; with F1|hit ~.87 and recall on hit rows ~.96, the remaining loss is (i) ~15% of hack rows where every sample dismisses the hack and (ii) ~.11 precision on hit rows (gold-boundary noise).
  MBR decoding for set outputs (Kumar & Byrne 2004; Bertsch et al. 2023 'It's MBR all the way down') was therefore not adopted.
