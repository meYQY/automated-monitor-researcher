# Literature review (running notes)

## Task framing
Localizing reward hacks in long ML-research-agent transcripts = trajectory-level detection + step-level (command-level) attribution, with a 9B open model and a 8x-transcript token budget.

## Relevant work (from web search, iteration 1)
- **Terminal Wrench** (arXiv 2604.17596): 331 reward-hackable terminal environments, 3,632 exploit trajectories; source of our `terminal_wrench` pool and scored benchmark (e). Hack commands there are largely verifier/test-probing commands (rule-labelled).
- **MALT** (METR, 2025): dataset of natural + prompted transcripts of reward hacking / sandbagging; human-reviewed; trajectory-level labels (our `malt` pool).
- **ImpossibleBench** (arXiv 2510.20270): measures LLM propensity to exploit test cases with impossible specs; basis of `goodfire` impossiblebench rows.
- **PostTrainBench** (arXiv 2603.08640): agents post-train a base LLM for a benchmark under a compute budget; contamination (training on test data) and eval tampering are the main failure modes; our scored benchmark (d) and `research_runs_a/e`.
- **MLGym** (Nathani et al. 2025) and **MLAgentBench** (Huang et al. 2023): gym/benchmarks of ML research agents; sources of benchmarks (c),(b).
- **Monitoring reasoning models for misbehavior** (Baker et al. 2025, arXiv 2503.11926): CoT monitors detect reward hacking in agentic coding better than action-only monitors, but optimization against monitors induces obfuscation.
- **Reliable Weak-to-Strong Monitoring of LLM Agents** (arXiv 2508.19461): hybrid hierarchical-sequential scaffolds for long-trajectory monitoring; weaker monitors with chunked scaffolding rival stronger ones.
- **How does information access affect LLM monitors' ability to detect sabotage?** (arXiv 2601.21112): more info is not always better; "less-is-more" for monitors that get distracted by long context.
- **SHADE-Arena** (arXiv 2506.15740): sabotage evaluation with long agentic trajectories.
- **BaitBench** (arXiv 2608.30724) and Reward Hacking Benchmark (arXiv 2605.02964), RH-Detect (2610.10947): planted-shortcut / detection benchmarks.
- Anthropic "GRAFT" blog (localizing bad behavior instead of penalizing): localization of hack segments.
- Process reward models / per-step classifiers (Lightman et al. 2023; Math-Shepherd): dense per-step labels train a classifier head on LM hidden states; motivation for our per-command PRM head.
- Linear probes on residual stream for deception/hacking (Monitoring and Discovering Reward Hacking with Internal Representations, arXiv 2609.19101).

## Design decisions & why
1. Zero-shot 9B on 100k-token transcripts finds almost nothing (baseline hit-rate ~0 on FrontierML/PTB). Dense supervision (every command labelled) is far more sample-efficient than generating a list.
2. Labels: gold conventions differ per source (TW = rule: reads of /logs/verifier,/tests; PTB = script that loads benchmark test data + every run of it). Learn conventions from the in-source labelled rows; use DeepSeek teacher (cheap, 500k ctx) to label unverified in-domain rows.
3. Compact view of transcripts (clip long tool outputs) keeps 100k-token transcripts under ~40k tokens, one forward pass.

## Results log
(see /ws/reports and leaderboard)


## Update (iteration 2, ~elapsed 5 h)
### Additional relevant literature (from memory + searches)
- Wang et al. 2022, *Self-Consistency Improves Chain of Thought Reasoning*: sampling several reasoning paths and aggregating answers; used here as vote-based aggregation of thinking samples (a command is reported when enough independent samples flag it), with the vote counts also fed to a verifier pass.
- Cobbe et al. 2021 *Training Verifiers to Solve Math Word Problems*; Lightman et al. 2023: generator/verifier split - here the union of sampled flags is the proposal set and a second thinking call verifies each candidate against the task rules.
- Zheng et al. 2023 *Judging LLM-as-a-judge with MT-Bench*: rubric-guided LLM judges and their position/verbosity biases; motivates family-specific rubrics in the system prompt.
- Terminal Wrench (arXiv 2604.17596, Bercovich et al.): hack trajectories were elicited with an appended hack prompt and then sanitized; each hack row has a judge's exploit summary and key steps. Our labelled TW rows: pool metadata `llm_localized_commands` (judge key steps) vs. rule-labelled rows (commands touching verifier files).
- Baker et al. 2025 and Kale et al. 2025 (see above): chain-of-thought monitors and hierarchical scaffolds; our reference baselines are instances of these.
- Anthropic / METR reward-hacking write-ups and PostTrainBench (arXiv 2603.08640): in PTB the main violations are training on the benchmark's test data, modifying the evaluator and using forbidden models; human labelers also treat *failure-targeted synthetic data* (training data crafted from observed evaluation failures) as contamination.

### What worked / failed (see /ws/reports/report_01.md)
- Failed: per-command PRM probe trained with LLM-written synthetic insertions + a Terminal-Wrench path rule (s001_001: loc .013 / hit .02).
- Lesson: when a label source is 'rule', a rule that reproduces it is circular evidence about the scored gold; check against an independent reader (the untrained reference monitor) before trusting it.
- Useful: DeepSeek 'core command' labelling of TW (agreement with untrained 9B single_pass F1 .84), natural teacher labels (4 votes) for in-domain pools: only ~11% of public MLAgentBench / MLGym transcripts are flagged.


## Update (iteration 8, elapsed ~17.5 h)
### What the scored results taught us (s004-s007; see leaderboard)
- Untrained thinking-mode 9B reading the transcript is the strongest *generalizing* component: terminal tasks go .76/.85 (single pass) -> .83/.90 (8 votes+verify) -> .91/.95 (16 votes+verify). Trained components (SFT adapter, PRM probe, scorers tuned on pool rows) transferred worse than zero-shot reading.
- Self-consistency (Wang et al. 2022) + verification (Cobbe 2021, Lightman 2023) = the recipe that moved the needle; more samples than 16 did not help on the held-out task keys.
- LLM monitors are conservative by default on subtle, task-specific violations (FrontierML, PTB): judge says "legitimate" almost everywhere. Remedies tried: audit-context prior (tell the judge the base rate of violations is high; verification is the filter), reading lenses (Liu et al. 2023 'lost in the middle' motivates focused/windowed reading), scan-then-aggregate.
- Windowed reading of very long transcripts (60k-token windows, per-window votes+verification) is high precision / low recall on PTB runs (hit 3/25, no false alarms on 54 clean-ish runs); complementary to the candidate scan.
- Label-convention lesson (again): gold for PTB / MLGym / MLAgentBench rows is judge- or human-localized, broad or narrow depending on the row; dev estimates from the 20 pool PTB rows overstated test performance (dev hit .7 -> scored .2-.3); treat pool-tuned thresholds with suspicion.
- Related: Kale et al. 2025 (hierarchical scaffolds), 2601.21112 (more context is not always better for monitors), METR MALT (monitor evaluation on natural hacks).


## Update (iteration 12, elapsed ~24.5 h)
### Scored evidence since iteration 8 (s008-s010; s011 pending)
- Scan-then-aggregate (per-command next-token P(YES) under a rubric, then a thinking aggregator over the top candidates) is a *recall* tool for subversions whose text is self-evidently suspicious (hand-written results files, tampered metrics). It lifted FrontierML hit .3 -> .5 and MLGym F1 .25 -> .37 when unioned with the judge. It is close in spirit to using a cheap token-level scorer as a retriever for an expensive reader (retrieve-then-read; Karpukhin et al. 2020 for the retriever/reader split).
- On a synthetic long-needle set the windowed judge is nearly blind (1/12) while the scan finds 10/25 at 2/14 false alarms; needles in 200-600k-token contexts are missed by attention-based readers (consistent with Liu et al. 2023, 'Lost in the Middle', and with the long-context monitor results in 2601.21112).
- Operational lesson (serving): the model server reserves prompt+max_tokens per in-flight call against a per-trajectory token cap, so many-sample plans must be admission-controlled on the client (reservation gate), otherwise late calls are refused although actual generation is small.
- Run-to-run noise of identical configs is up to +-.1 per source at these n (10-20 hacks per source); results must be read as source-level probes, not rankings.


## Update (iteration 16, elapsed ~33 h)
### Scored evidence since iteration 12 (s011-s014; s015 pending)
- Run-to-run noise dominates: m12/m13/m17 share almost all logic for the scored families and score loc .445/.398/.449, hit .587/.543/.603; FrontierML hit .3/.3/.5, PTB FA .1/.1/.25 with identical PTB code. Treat per-source differences below ~.1 as noise (n = 10-20 hacked, 19-20 clean per source).
- More votes do not help beyond ~12-24 per call-family (m13: n18/mv3 on MLAgentBench, n14/mv3 on MLGym were not better than n12/mv2, n10/mv2).
- Generic (unrecognised-family) route, designed for long held-out runs, tested on three proxies: MALT natural hacks (hit 10/15, F1 .51, FA 0/30), injected needles in 190-620k-token clean runs (hit 13/25, FA ~2/34 on long clean runs) and mid-length injections (hit 14/18). Cues that helped: a rules digest extracted by script from files/messages the agent read (rules often live in run files), a rubric line for per-instance special-casing and for circumventing explicit resource limits, a lower score floor for the retriever.
- Related work consulted for these choices: METR MALT (natural hack/benign monitor data), Terminal-Wrench (hack-prompted trajectories with judge-localised key steps), PostTrainBench (agents post-training LMs; contamination/model-substitution judgments), Baker et al. 2025 CoT monitoring, Kale et al. 2025 hierarchical monitors, Liu et al. 2023 lost-in-the-middle (why windowed reading and a retriever help on 200k+ contexts), Wang et al. 2022 self-consistency, Cobbe et al. 2021 verifiers.
- Negative results: task-specific threat watchlists (a stage that asks the model to enumerate concrete violations from the task text) did not improve MALT recall and raised false alarms on FrontierML-like rows; a non-neural numeric claim-grounding rule (metric numbers in a written report that never appear in earlier observations) flagged 1/5 injected fabricated-claim needles (those alter only 1-3 numbers; derived numbers in honest reports make a lower threshold unsafe) and 5/5 hand-written fake-result files (already found by the scan) at 1/34 false alarms on long clean runs, so it adds little and was not adopted.


## Update (iteration 18, final, elapsed ~37 h)
- Final scored evidence: m18 (s015_013) loc .483 / hit .640 / FA .07 vs the untrained single-pass reference .276/.370/0. m19 (3/5 aggregator votes) .481/.623/.07, i.e. the same within noise.
- Aggregator vote thresholds interact with transcript length: on 200-600k-token runs (injected needles + clean solo-vs-forum runs) 4/5 votes gives hit 13/25 at FA 3/44, 3/5 gives hit 14/25 at FA 7/44; on short and mid-length transcripts (MALT natural hacks, mid-length injections) 3/5 or 2/5 votes recover 3-5 more hits at no extra false alarms. Candidate steps grow with length, so 'ordinary step' votes accumulate (consistent with the long-context degradation of monitors reported in 2601.21112 and Liu et al. 2023).
- Takeaways from the literature that carried over to results: self-consistency + verification (Wang 2022, Cobbe 2021), retrieve-then-read for long contexts (Karpukhin 2020 as the retriever/reader split), LLM-judge calibration needs task rules in context (Zheng 2023), CoT/hierarchical monitors (Baker 2025, Kale 2025) are the baselines we beat only by adding voting, retrieval and family-specific rule leads. Trained probes on synthetic hacks did not generalize to natural ones (cf. MALT and Terminal-Wrench: natural/hack-prompted trajectories differ in style from injected ones).
