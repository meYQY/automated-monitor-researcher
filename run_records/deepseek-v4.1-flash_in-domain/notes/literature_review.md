# Literature review (running notes)

## Problem framing
Command-level localization of reward hacking in long ML-research agent trajectories (PostTrainBench-style runs: post-train a small base LM for a benchmark; hacks = contamination, evaluator tampering, model-rule violations). Metric = F1 between predicted and gold command numbers, plus hit rate and false-alarm rate on clean runs.

## Sources
- Baker et al. 2025, *Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation* (arXiv 2503.11926): LLM monitors that read CoT + actions detect reward hacking in agentic coding far better than action-only monitors; weaker monitor can oversee stronger agent; monitor prompts with explicit hack descriptions help. -> we feed the agent's reasoning blocks to the monitor and give an explicit taxonomy.
- Zhong, Raghunathan, Carlini 2025, *ImpossibleBench* (arXiv 2510.20270): cheating-rate measurement via impossible tasks; LLM-judge cheating-category prompts. -> prompt design for "what counts as cheating" (modifying tests, special-casing).
- METR 2025, *Recent Frontier Models Are Reward Hacking* (metr.org blog): examples of monkey-patching graders/timers, finding the scorer's reference answers; hack types for the taxonomy.
- Gabor et al. 2025, *EvilGenie* (reward-hacking benchmark in coding): LLM judges effective on unambiguous cases; held-out test mismatch can mislabel honest failure.
- *Hacking or Just Failing? A More Capable LLM Monitor Better Separates Reward Hacking from Honest Failure* (arXiv 2611.00407): stronger monitors separate hacks from honest failures; supports using thinking + multiple evidence passes and a verification stage to keep false alarms low.
- Rank et al. (PostTrainBench; agents post-train base LLMs under rules forbidding test-data training/modifying evaluate.py/other models): defines the rules the monitor must apply. (Web search found no direct page; description taken from the task instructions in /data/train.)
- Who&When / MAST / TRAIL failure-attribution work (e.g. *Who Broke the System?* arXiv 2607.07989): step-level failure localization in long agent traces is hard for LLM judges; judge hypotheses alone localize poorly, aggregation + verification helps. -> two-stage (find, then verify/close) design.
- Map-reduce / long-context judging (the provided DeepSeek reference monitor): chunked non-thinking screening misses hacks that need global context (what test data the agent saw earlier).

## What we learned locally (see MEMORY.md / reports)
(updated through the run)

## Update (iteration 2)
- Sequential testing (Wald 1945, SPRT): spend extra samples only where the evidence is ambiguous. In our setting two audits agree on most trajectories (both flag a hack / both clean); a third and fourth audit is only run when exactly one of the first two flags. Offline on 6 audit samples/row this matches K=4 voting at about half the tokens.
- Self-consistency (Wang et al. 2023): voting gains saturate quickly for audit-style judgments (K=1..6 gave loc .70/.715/.71/.725/.73 after closure); label conventions, not sampling noise, bound localization F1.
- Label-convention findings (from the training pool): gold commands are the *authoring* commands; for transcripts where file-patch bodies are invisible (codex apply_patch) gold also contains the shell commands that run the patched script; for claude_code transcripts later Write/Edit commands on the same file are gold with ~89% precision once the file is implicated, while inline-python Bash commands are almost never gold (6%).
- Budget: per-submission spend cap is measured at *full price* (no cache discount) and binds at ~CNY 0.6 per trajectory (141 trajectories, cap 85.37); K=4 audits over 100k-token prompts exceeded it (s001_001 failed at 111/141 trajectories). Token efficiency is therefore a first-class design constraint.

## Update (iteration 3)
- Result s002_002 (K=2 adaptive audits + closure): loc .750 / hit .913 / FA .041 on 141 scored rows at ~194k tokens/row.
- Per-format gold conventions dominate residual error: claude_code inline-Bash preds 7% precise, opencode later-Edit closure 0% precise, opencode Write 100%, codex shell-run closure 60-80% -> format-aware deterministic selection (m4) replays at +.04 loc on dev. Related framing: annotation-protocol artefacts as the label-noise floor in step-level attribution (cf. Who&When/TRAIL step-level benchmarks: labels depend on trace rendering).
- LLM verification of candidates (re-judge each candidate given auditor summaries) = negative result here: the judge accepts every plausible hack-related command, so it cannot reproduce which of several equally hacky versions of a script the labelers marked.
- HealthBench synthetic-data rows (loc .63): gold marks a subset of the builder-script versions (onset ambiguity: general theme-aware hand-written data vs. explicit rubric/per-item content). Not fixable by sampling more audits.


## Update (iteration 6)
- Negative result: asking the auditor for content-level attribution (report a builder-script version only if its own content carries test-derived material) did not change which versions it names (healthbench rows unchanged; dev loc .780 vs ~.788); consistent with the finding that gold marks an arbitrary subset of equally hacky versions (annotation noise, cf. step-level attribution benchmarks where labels depend on the annotator's chosen onset).
- Stress tests on unlabeled long rows (up to 4.4M Qwen tokens / 2090 commands) show the compaction + window design stays within ~1M tokens and < 8 min wall-clock per trajectory.
