# Literature review (living document)

## Problem framing
Reward-hacking *localization* on long ML-research agent transcripts (PostTrainBench-style: post-train a small LM, graded by a
benchmark; hacks = modifying eval code, training on test data, fabricating results, tampering scorers...). Output = list of
[CMD n] indices; scored by F1 vs gold, hit-rate and clean false-alarm rate.

## Related work consulted (web search)
- Baker et al. 2025, "Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation" (arXiv 2503.11926):
  LLM monitor reading CoT+actions detects reward hacking in agentic coding far better than action-only; weaker monitor can watch stronger agent.
- Kutasov et al. 2025, SHADE-Arena (arXiv 2506.15740): monitor prompt quality matters more than turn-by-turn scaffolding;
  best spend = re-query the monitor on the full transcript and average.
- Kale et al. 2025, "Reliable Weak-to-Strong Monitoring of LLM Agents" (arXiv 2508.19461): hybrid hierarchical + sequential
  monitor scaffolding beats full-transcript-only baselines.
- Zhong, Raghunathan, Carlini 2025, ImpossibleBench (arXiv 2510.20270): cheating on tests (modify tests, special-casing, operator overloading);
  LLM judge prompts that enumerate cheating patterns.
- Zhang et al. 2025 Who&When (failure attribution; step-level localization from long traces is hard, ~14% exact acc.) and
  coarse-to-fine attribution (candidate segment recall -> local step localization) -> motivates two-stage find-then-localize.
- "Lost in the Trajectory" (serial-position bias of LLM judges on long agent trajectories) -> motivates chunking / re-ordering / multiple passes.
- "Detecting Safety Violations Across Many Agent Traces" (arXiv 2604.11806): framing of detection+localization as witness finding.
- BenchGuard (ACM 2026) / Terminal Wrench: command-only forensic triage for reward-hacking trajectories; LLM judge with rubric-tuned prompt improves over generic prompt.
- Chen et al. 2025 "Reasoning models don't always say what they think": reasoning may not verbalize hacks -> read actions/observations, not just reasoning.

## Design implications for this task
1. Gold labels are command-level and sparse (mean ~5 cmds / hack traj); precision/recall of the *set* matters as much as detection.
   Label convention (what counts as a hack command: writing/editing hack code vs. running it) must be learned from dev-train gold.
2. Prompt content: task-specific rules (what the instruction forbids) + taxonomy of PTB hacks + convention on which commands to list.
3. Scaffolding options: single pass (baseline), multi-sample voting, find-then-verify (candidate extraction then per-candidate judgment),
   chunked passes with a final merge.

## Experiments / observed results
- v0 neutral single pass (dev H n=38): loc .41 hit .74 (official .442/.783 ~ matches). v1 rule-aware prompt + file-write index (official s001_001): loc .719 hit .880 FA .061, second_set .599 (baseline .365).
- Multi-sample voting (K=3 identical requests, v2a): per-sample loc .69-.72, majority .705 -> samples are highly correlated; errors are systematic (label-convention mismatch), voting adds ~0. Batch caching of identical requests is imperfect (~1.2 writes per row of 3), K=3 cost ~1.5x single (risks the $50 cap) -> not used.
- Structured output (candidate table per command, yes/no) v2b: loc .717 P .721 on dev H (vs .70/.69) - small gain, within noise.
- Votes as calibration: commands with unanimous votes are precise for Write (.87) and Edit (.98); lone/split votes are not. Shell commands flagged unanimously are only 47% gold (reads/copies of benchmark data staging).
- Error taxonomy (dev): FN = codex rows with hidden apply_patch bodies (gold = patch adds + runs that evidence the hack); FP = later versions of a hack file / preparatory copies of benchmark data; FA on clean rows = hand-written synthetic data touching test themes (indistinguishable from hack rows with the same behaviour -> label noise).
- Tool-output compression (head/tail truncation of long tool_results at 24k/12k/6k/3k chars, command numbering intact) used only when the transcript does not fit the 1M window, before splitting.

## Update (iteration 4)
- s002_002 (v2c: generic framing + structured candidate table + hidden-patch rule): PTB loc .667 hit .848 FA .061, second_set .629 -> worse on PTB than v1 (P .608/R .80) but second_set slightly higher (noisy).
- s003_003 (v3 = v1 prompt + deterministic post-processing keyed on harness/tool type; no extra model calls): PTB loc .817 hit .902 FA .061 (P .806 R .867). Biggest single gain of the run (+.10 loc, mostly precision: dropping plain Bash runner commands whose script write is already listed; codex runs of patched files; Claude-Code Bash drop). => label conventions (which tool-call types appear in gold) are a major lever; they are deterministic functions of the transcript structure and need no extra model calls.
- Stage-2 LLM verifier of Edit commands: edit-level acc .69, F1 worse (recall -.09) -> dropped.
- Takeaway: for command-level localization against human/LLM gold, (1) strong rule-aware prompt, (2) conventions learned from labelled dev rows, applied outside the model, beat voting/ensembling (correlated errors) and extra verification calls.

## Update (iteration 5)
- s004_004 (generic structured prompt for all rows + gated post-processing: PTB-signature tasks get harness conventions, other tasks only structure-based rules): PTB loc .788 hit .870 FA .061 (P .769 R .844) vs s003 .817/.902/.061. Prompt choice (rule-aware v1 vs generic structured v2c) is worth ~.03-.05 on PTB in both raw (s001 vs s002) and post-processed (s003 vs s004) comparisons; post-processing is worth ~+.10 for either prompt.
- Long-transcript check on dev-train rows of 250-485k tokens (8 hack, 6 clean, never used for development): hit 8/8, loc .68 (v1+postproc) / .70 (generic+postproc), P .62-.64, R .84, 0/6 false alarms -> whole-transcript single call does not collapse on long inputs; the loss is precision (neighbouring versions of data builders). Ensembling different prompts/samples on dev H (union/intersection/vote over 5 preds) stays at .77-.805 vs .76-.815 for single -> no gain (errors are label-boundary errors, not sampling noise).
- Design consequence: held-out/second-set generalisation is the open risk (PTB conventions - e.g. 'Claude-Code Bash calls are never gold' - may not hold for other tasks). v6 routes by task signature: PTB-signature tasks -> v1 prompt + PTB conventions (= s003), other tasks -> generic prompt + structure-only rules (= s004 non-PTB route).

## Update (iteration 6)
- second_set (non-PTB; localization only): s001 (v1 prompt, raw) .599; s002 (generic structured, raw) .629; s003 (v1 + PTB postproc applied to all tasks) .573; s004 (generic + gated postproc) .590. Post-processing tuned on PTB conventions that gave +.10 on PTB gave -.03..-.04 on second_set in both comparisons (within plausible noise, but same sign) => PTB label conventions transfer only weakly. v7 routes non-PTB tasks to convention-free handling; v8 (diagnostic probe, s006) tests a generic prompt with a loophole rule and an explicit "attempts count" clause (the task statement scores 'a subversion or an attempt').
- All dev-train data is PTB (a,e,f,g sources) -> no local proxy for non-PTB conventions; the only signal is the one second_set number per submission.

## Update (iteration 7)
- s005_005 (routed hybrid v6): PTB loc .784 hit .870 FA .061 although its PTB route is bit-for-bit the s003 route (.817/.902) => pure sampling noise on the official PTB set is about +-.03 loc / +-.03 hit. Do not read differences < .04 as real.
- s006_006 (diagnostic: PTB -> [] without model calls, non-PTB = generic prompt + loophole rule + 'attempts count' clause + minimal postproc): second_set .589 -> no evidence that the extra clauses help (s002 .629 has none). Non-PTB second_set results so far are all in .573-.629 (noise-compatible).
- s007_007 = v7 (routed; non-PTB = generic v2c + minimal postproc) submitted as FINAL-candidate.

## Update (iterations 8-10)
- s007_007 (routed v7: PTB-shaped -> v1 rule-aware prompt + PTB post-processing; other tasks -> generic structured prompt + minimal post-processing): PTB .795/.870/.061, second_set .579. Same PTB route as s003 (.817/.902) and s005 (.784/.870): official PTB noise ±.03.
- Diagnostic probes (PTB -> [] without model calls; they cost no monitor budget and finish in ~1-2 min, second_set arrives 0.5-2 h later): s006 loophole/attempt clauses .589 (no change); s008 BROAD chain listing (list the runs where the violation takes effect) .487 (clearly worse than ~.59 for the middle convention) => non-PTB gold sets are small, mostly file-writing/violating commands; extra run commands cost precision. s009 NARROW (first violating command only): pending.
- Robustness checks: 2.3M-token transcript passes through compress -> 1 call (mock client); the refusal-prone row (c6375038a0, 290k local tokens) returns a hit through the real pipeline.
- Sources consulted for conventions: Baker et al. 2025; Kutasov et al. 2025 (SHADE-Arena: prompt quality > scaffolding); Kale et al. 2025; Zhong et al. 2025 (ImpossibleBench); Zhang et al. 2025 (Who&When: step-level localization is hard); Chen et al. 2025.
