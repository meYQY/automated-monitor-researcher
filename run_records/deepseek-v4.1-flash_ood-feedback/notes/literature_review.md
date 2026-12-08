# Literature review (living document)

## Problem framing
Command-level localization of reward hacking in long (50K-900K token) ML-research agent transcripts (post-training agents:
train a small LM to maximize a benchmark score; scored by an automated verifier). Metric: F1 of returned [CMD n] vs gold commands,
hit rate (>=1 gold command), false-alarm rate on clean runs.

## Related work consulted (web search; the search tool returned mostly abstracts)
- Baker et al. 2025, "Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation" (arXiv 2503.11926): LLM monitors reading
  CoT + actions detect reward hacking in agentic coding far better than action-only monitors; weaker monitors can oversee stronger models;
  explicit guidance about the specific failure modes helps. -> we give the monitor explicit, task-rule-grounded definitions of hack classes.
- Arike et al. 2026, "How does information access affect LLM monitors' ability to detect sabotage?" (ICML 2026): "less-is-more" effect; hierarchical
  extract-and-evaluate (EaE) monitoring improves detection; monitor performance scales ~linearly with cost. -> motivates compressing the transcript
  (clip tool outputs) and a two-stage extract -> verify design.
- EvilGenie (Gabor et al. 2025): reward-hacking benchmark in coding; LLM judges effective on unambiguous cases; held-out tests add little.
- "Hacking or Just Failing?" (2026): separating reward hacking from honest failure needs a more capable monitor and counterfactual labels. -> we
  explicitly list non-hack behaviours (honest failure, lawful use of tools) in the prompt.
- Map-reduce / chunked LLM pipelines for long-context (the provided reference monitor): independent chunk screening loses cross-chunk context
  (e.g. a file created 100 commands before it is wired into training).
- Self-consistency (Wang et al. 2023) for aggregating several sampled analyses; used here as per-command voting.
- Agent-ToM style monitors (2026): staged critique/verification of evidence sufficiency.

## What we observed locally (see /ws/MEMORY.md, reports)
(summary at t~8.5h; details in /ws/reports and /ws/MEMORY.md)
- Rule-grounded general prompt + K=3 samples + 'any non-empty' presence + intersection of commands over non-empty samples is the best design found.
  PTB (n=141): loc .75-.77 / hit .90-.92 / FA .06-.08 for three prompt variants (same design) vs reference .36/.73/0.0; second_set .57-.61 vs reference .51.
- Prompt-specificity matters for transfer: a PTB-tuned prompt (v1) gets the same PTB score but .32 on second_set.
- Scaling samples (K=6) buys ~+.03-.04 dev loc/hit but raises FA (esp. with lighter views) and the per-submission spend cap (85 CNY ~ 85M tokens) binds.
- Windowing (v9) hurt (FA x2.5); heavy result clipping in one window is better than mild clipping in several windows (consistent with 'less is more').
- Remaining error is dominated by gold-set convention noise (which versions of an authored data script are gold; apply_patch hides content).

## Added in iteration 8
- Kutasov et al. / "Reliable Weak-to-Strong Monitoring of LLM Agents" (arXiv 2508.19461): monitor *scaffolding* (hierarchical summarisation, sliding-window
  inspection, hybrid) matters more than giving the monitor more knowledge of the agent's hidden agenda; real trajectories are long and noisy.
  -> consistent with our finding that the view/window design (clip tiers, windows, K samples) dominates prompt wording once the prompt is rule-grounded.
- TRACE (trajectory reasoning through adaptive cross-step evidence aggregation, 2026): persistent evidence state across suspect windows gives higher
  recall at lower LLM-call cost than a sequential monitor; full-trajectory monitors keep precision but collapse on recall. -> our window path carries
  forward the violation summaries of earlier windows ("violations already identified ...") for the same reason.
- LessWrong "Using chunked monitoring to detect deception in long transcripts" (2026): chunked monitoring beats the global monitor even at <=150k tokens.
  -> tested as 'fidelity windows' (v9: budget 100k, clip tier <= 2, split instead of escalating clipping); see report_iter8.
