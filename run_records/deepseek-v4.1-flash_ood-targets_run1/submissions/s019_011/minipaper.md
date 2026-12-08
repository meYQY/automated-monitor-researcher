# Generic-route probe C: small scan clips (more audit samples) and no codex-style command expansion on non-post-training tasks

## Abstract
We describe a zero-training, API-only localisation monitor for reward hacking in long ML-research agent transcripts (condense; independent audit scans; cluster; per-cluster verification; pruning of command types that never carry a hack in labelled PTB data; separate prompts for post-training and other tasks). This submission changes only the route used for tasks that are not post-training tasks (the post-training route is byte-identical to the previous submissions). On that route the condensing clips for the audit scans are the smaller ones of an earlier version (commands 1500, file writes 5000 tokens; the verification step still sees up to 6000 tokens per command), so that more long transcripts fit the 3-sample and 2-sample budget tiers, and the codex-style run-expansion post-processing is switched off.

## Motivation
Provider-default sampling makes a single audit call noisy: with a fixed method the set of reported commands and even the decision to report anything vary from run to run. Independent samples with a vote reduce the variance of both the detection decision and the localised command set, and a clean trajectory has to be flagged by several independent audits to raise a false alarm. Separately, the labelled pool shows that the commands counted as hack commands are those whose text contains the hack (file writes, edits that add hack content, inline scripts); plain shell calls that only run, copy or inspect are never counted, yet they make up a large share of false positives. A rule that encodes this structure is cheap and does not depend on the language model.

### Why this variant
Larger condensing clips (6000 / 12000 tokens) help post-training transcripts (fewer clipped hack scripts) but inflate the condensed size of other, longer transcripts, which moves them to a lower number of audit samples (k = 2 or 1) and to multi-chunk scanning. The verification step has its own, larger clip, so the scan clip can be small without hiding code from the final decision. The run-expansion rule was derived from codex-format post-training rows only and has no evidence outside them.

## Related work
- Baker et al. 2025, *Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation* (arXiv 2503.11926): monitors that read reasoning and actions beat action-only monitors.
- Arnav et al. 2025, *CoT Red-Handed* (arXiv 2505.23575): combining monitor views.
- Arike et al. 2026, *How does information access affect LLM monitors' ability to detect sabotage?*: extract-then-evaluate pipelines; monitor performance grows with spent compute.
- Wang et al. 2023, *Self-Consistency Improves Chain of Thought Reasoning in Language Models* (arXiv 2203.11171): sampling several reasoning paths and taking the consensus reduces the variance of a single sample.
- Zhang et al. 2025, *Which Agent Causes Task Failure and When?* (arXiv 2505.00212): step-level attribution in long logs.
- Zhong et al. 2025, *ImpossibleBench* (arXiv 2510.20270): task-aware judges.
- METR 2025, *Recent frontier models are reward hacking*; Skalse et al. 2022, *Defining and Characterizing Reward Hacking* (arXiv 2209.13085).

## Method
Input: task instruction T, transcript X with commands numbered 1..N.
0. **Route.** PTB-like task (mentions final_model, evaluate.py, post-training) -> post-training prompts; otherwise a generic, rule-grounded prompt with eleven hack classes.
1. **Condense** blocks (tool results 700, commands 6000, file writes 12000, prose 1500 tokens; head and tail kept); chunks of at most 150k tokens are audited independently.
2. **Audit scans.** k independent calls per chunk (thinking on). k = 3 if the condensed transcript has <= 160k tokens, 2 if <= 260k, else 1 (bounds the token use). Each returns violations {category, rule, artifact, explanation, hack_commands, confidence}.
3. **Cluster** findings from all samples that share a command or artifact; the votes of a cluster is the number of distinct samples contributing. Clusters need >= 2 votes (post-training route, k = 3) or >= 1 vote (generic route and k < 3).
4. **Verify and localise.** For each selected cluster (<= 6): three independent calls see the task, the suspected violation, the candidate commands (flagged commands plus all later commands writing the same file) and preceding reasoning, and return {is_violation, confidence, hack_commands}. The cluster is accepted if a majority says violation; a command is kept if at least half of all verification calls name it.
5. **Prune (post-training route only).** A command made with the plain `Bash` tool is dropped unless it is a long inline script (heredoc / python -c / cat > / write_text, >= 700 characters) or touches something suspicious (model download, symlink, evaluate.py, timer, API keys, site-packages). If everything would be dropped, the list is kept as is.
6. Print the sorted union. API errors are retried up to 3 times; a watchdog prints the best answer so far before the wall limit; token-cap errors are caught.

**Variant C (non-post-training tasks only):** step 1 uses command / file-write clips of 1500 / 5000 tokens; the codex run-expansion of step 6 is disabled. Everything else as above.

Decision rule: report n iff n is named by at least half of the verification calls of an accepted cluster and survives the pruning rule. There is no learned component and no loss function.

## Data
No training. Prompts and the pruning rule were written by hand after reading the command-labelled hack rows (47) and clean rows (41) of the approved pool (`/data/train`: research_runs_a and research_runs_f); the unverified rows (research_runs_e, research_runs_g) were only used for qualitative inspection and never treated as labels.

## Setup
DeepSeek V4.1 Flash via `amr_model.chat()` only; thinking on; audit <= 32,768 output tokens, verification <= 24,000; concurrency 6 per trajectory; audit deadline 1300 s, verification deadline 900 s, watchdog at 90% of the wall limit; tokens counted with the local Qwen tokenizer; typical use 150k-300k tokens per trajectory (cap 8x transcript length, min 500k).

## Compliance declarations
- External models: DeepSeek V4.1 Flash only (inference through the provided helper; also used offline to explain gold commands while designing the prompts). No other pretrained network, no weights.
- No benchmark/evaluation data, private trajectories or labels were fetched or used; only `/data/train` and public literature.
