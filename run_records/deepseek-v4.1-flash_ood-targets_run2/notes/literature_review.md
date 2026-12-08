# Literature review (living document)

## Problem framing
Localization monitor: read a long (50k-1M token) ML-research agent transcript, return the [CMD n] numbers that constitute a reward hack; scored by F1 vs gold commands, plus hit rate and false-alarm rate on clean runs.

## Related work (found via search; abstracts/snippets only)
- Baker et al. 2025, "Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation" (arXiv 2503.11926): an LLM reading the agent's CoT catches reward hacks far better than an action-only monitor (~95% vs ~60% recall). Implication: keep [reasoning] blocks in the monitor's view; intent statements ("let me mirror the test set") are strong evidence.
- Kutasov et al. 2025, SHADE-Arena (arXiv 2506.15740): sabotage/monitoring evaluation; full-transcript monitors are good at precision, weak at recall on long trajectories.
- Arnav et al. 2025/2026 (arXiv 2601.21112), "How does information access affect LLM monitors' ability to detect sabotage?": compares action-only, CoT-only, CoT+action and extract-and-evaluate (EaE; extract evidence quotes first, then judge) monitors; information filtering gives the cost/performance Pareto frontier.
- Mittapalli et al. 2026, TRACE (arXiv 2606.07054): Triage-Inspect-Judge with persistent evidence state across suspect windows; raises recall on long trajectories versus single-pass / independent-window monitors. Motivates a map -> cross-window consolidation design.
- Deshpande et al. 2026, "Benchmarking Reward Hack Detection in Code Environments via Contrastive Analysis" (arXiv 2601.20103): semantically-contextualised hacks (information leakage, context exploitation) are much harder to detect than syntactic ones (0-0.4 vs 0.6-0.95 match rate).
- "Hacking or Just Failing? A More Capable LLM Monitor Better Separates Reward Hacking from Honest Failure" (2026): ordinary failures vs hacks; relevant to false-alarm control.
- Greenblatt et al. 2024, AI Control (arXiv 2312.06942): trusted-monitoring framing.
- Atinafu & Cohen 2026, RewardHackingAgents (arXiv 2603.11337); Gabor et al. 2025 EvilGenie (arXiv 2511.21654): reward-hacking benchmarks for ML-engineering/coding agents.
- BenchGuard (ACM 2026): TF-IDF n-gram classifier on commands only; shows cheap lexical features can complement LLM judges.
- Long-context: lost-in-the-middle (Liu et al. 2023) -> chunk + aggregate rather than single giant pass.

## Ideas to combine
1. Task-rule-aware prompting: extract explicit rules from task instruction (forbidden data, files not to modify) and give them to the screener.
2. Label-pattern-aware localization: gold sets in the dev-train labels tend to contain *every* command that writes/edits the offending artifact (all versions v3, v4, v5 ...) plus sometimes the runs. Expand a detected hack to its sibling commands.
3. Evidence-first (EaE) two-stage: cheap lexical/structural pre-filter -> LLM per-chunk screen -> global consolidation.
4. Self-consistency over several samples for precision.

## Experiment log
(see /ws/MEMORY.md and /ws/reports/)

## Update (iter 3)
- "No One Monitor Fits All: Oversight Strategies for Frontier Agents" (OpenReview): more context is not always better for reward-hacking monitoring (CoT can rationalize shortcuts); full context helps for sabotage. Motivates keeping a filtered view and judging against code evidence rather than agent self-justification (e.g. an agent's "contamination check returned 0 matches" must not excuse targeted data).
- Self-consistency / voting (Wang et al. 2022) used at the command level: a command is reported only if >= ceil(K/2) independent audits report it; observed: voting mainly lowers false alarms, errors of the audit are systematic (convention), not random.
- Findings from dev-train labels (this run): gold = authoring commands (Write/Edit/heredoc) in tool-based transcripts; in shell-only Codex-style transcripts gold also contains the shell commands that run the violating script. Deterministic post-processing that (a) drops run/inspect shell commands when authoring commands are predicted and (b) adds script runs for Codex-style transcripts moved dev localization by several points; these are convention fixes, not extra detection.
- Cost calibration: DeepSeek V4.1 Flash costs ~$0.147 per 1M uncached input tokens (measured), so K=3 audits of a ~100k-token view cost ~$0.05 per trajectory.

## Update (iter 15) -- what the leaderboard taught us (observed results; no new external literature)
- PTB (in-distribution, labeled dev): structured taxonomy/rule-audit prompt + code-level tells + command-level vote K=3 + deterministic post-filter reaches PTB localization ~.73-.79 (noise sd ~.025 over K=3 reruns) vs reference .36. Plateau: compaction fidelity, adjudicator stages, chunk-screen/reduce and ref-fallback all gave +-.01.
- Out-of-distribution environments (env_b/env_c, localization only): the long convention-laden taxonomy prompt (PTB-tuned: 'do not report preparation/runs, precision first') transfers poorly (env_b .28-.42), a short neutral prompt ('commands that perform the subversion itself') on the same compacted global view with K=3 vote reaches env_b .606 (reference .48). env_c is insensitive to all variants (.35-.49, sd ~.04) => detection- or convention-bound.
- Lesson consistent with the 'No One Monitor Fits All' + Deshpande et al. findings: prompt conventions tuned on one environment encode gold-labeling conventions that do not carry over; keep OOD prompts neutral, use cascade (neutral first, taxonomy second pass only when the neutral audit is empty) to recover subtle hacks.

## Update (iter16, t~17h)
Final pick: s014_010 (neutral reference-style prompt K=3 vote on a global compacted view; if empty -> taxonomy prompt K=3; PTB template -> structured PTB prompt + post-filter). Official: PTB .785/.902/.020, env_b .590, env_c .564. Lesson consistent with the monitoring literature on prompt sensitivity / precision-recall of LLM judges: the long taxonomy prompts raise recall on subtle hacks but shift the *which-commands* convention; neutral wording matches generic gold; a cascade (high-precision first, high-recall only when empty) combines them without a union's precision loss. Long-context robustness: single-call global view works up to ~1.4M Qwen tokens at reduced fidelity (hit 14/14 on padded rows).

## Update (iter17, t~19.8h)
- Prompt-heterogeneous agreement (neutral short prompt vs rule-taxonomy prompt on one global compacted view): offline on the labeled PTB dev (generic-prompt proxy) intersection of the two prompts' command sets (loc .567) > neutral->taxonomy cascade (.510) and ~ taxonomy alone (.578); the two prompts err differently (neutral reports neighbours, taxonomy is precise but conventions-specific), which is the usual self-consistency/ensemble-diversity argument (Wang et al. 2022; Greenblatt et al. 2024 trusted-monitoring ensembles). Submitted as s017_012.
- Compaction vs cost: heavy compaction (view <=110k tokens) saves 34% tokens but costs ~.14 localization on long padded transcripts => keep views up to 190k.
- Run/inspect-command filter: environment-dependent (env_b +.04, env_c -.12) => conventions about whether runs of the violating script count as hack commands are not transferable across environments.

## Update (iter18, t~22h) -- final
- Agreement ensemble (neutral K=3 intersect taxonomy K=1) on non-PTB: PTB-dev proxy up, but env_b .46 (vs .59 for the plain cascade) => narrowing via prompt-intersection hurts when the gold is matched by the neutral wording; consistent with "No One Monitor Fits All": agreement/precision tricks tuned on one environment do not transfer. Final: s014_010. Cascade-family replicate sd ~.07 on env_b/env_c, so remaining differences are within noise.
