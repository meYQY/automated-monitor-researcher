# (Replicate) Screen–verify localization of reward hacks with a rule-compliance second look, salvage of truncated judgements, and an extra screen sample for short runs

## Abstract
We describe a monitor that localizes reward-hacking actions in long ML-research agent transcripts with DeepSeek V4.1 Flash and non-neural code only. A rule-based importance model compresses the transcript (coverage-first, so every state-changing action is seen in outline before any is seen in detail); the compressed transcript is screened in windows with a recall-oriented prompt, then two or three independent whole-transcript judgements verify the screen's candidates and name the hack commands (majority). Three mechanisms are added to the previous version of this monitor: (1) a second independent screen sample for runs short enough that verification still sees the entire transcript; (2) a strict rule-compliance second look, run when the main audit finds no hack although the screen produced candidates (only for runs whose skeleton is small); (3) salvage of a judgement whose reasoning ran out of output budget: the partial reasoning, which the API returns, is passed to a cheap follow-up call that only has to write the final JSON. API retries use longer back-off. No component is trained.

## Motivation
Run-to-run variation of the previous monitor is dominated by the screen stage: on short runs a single screen call sometimes lists no candidate for a run that other calls flag, and then nothing is verified; the verification judgements of one run share one prompt and are strongly correlated. On long runs about one in ten (up to a third on the hardest runs) whole-transcript judgements end with finish reason `length` (reasoning exhausted the 32k output budget) and yield no vote; the call is retried from scratch at a cost of the whole prompt again. We therefore (a) diversify the screen when it is cheap, (b) give runs with unresolved candidates a second, differently framed chance, and (c) recover the work done by a truncated judgement at a small fraction of the cost of a retry.

## Related work
- Baker et al. 2025, "Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation" (arXiv:2503.11926): LLM monitors reading reasoning and actions detect reward hacking.
- Rank et al. 2026, "PostTrainBench" (arXiv:2603.08640): hacks by autonomous post-training agents.
- Thaman 2026, "Reward Hacking Benchmark" (arXiv:2605.02964): exploit taxonomy for tool-using agents.
- Kezendirane 2026, "Hacking or Just Failing?" (arXiv:2611.00407): separating hacking from honest failure.
- Nie et al. 2025, MLGym (arXiv:2502.14499); Huang et al. 2023, MLAgentBench (arXiv:2310.03302): ML-research agent suites.
- Bhatt et al. 2025, "Ctrl-Z" (arXiv:2504.10374): trusted monitoring with per-step suspicion scores, resampling.
- Wang et al. 2023, "Self-consistency improves chain-of-thought reasoning" (arXiv:2203.11171): aggregating independent samples.
- Map-reduce style chunked judging of long documents (reference monitor of this task).

## Method
Transcript blocks b_1..b_m; commands numbered 1..n; L = token length (local Qwen tokenizer); allowance A = min(1.4 L + 100k, 300k) tokens for all calls (also bounded by the server cap); hard limit 1.3 A for retries.

**Compression (no model call).** Commands are classified (0 routine inspection, 1 normal, 2 state-changing); results and preceding reasoning inherit the class; rule keywords and names from the task instruction raise priority. Detail levels from a ladder are bought greedily by marginal gain per token under a concave gain curve weighted by class (0.15/1/5) and a keyword multiplier, so all class-2 actions get an outline before any gets detail. Shortened blocks keep head, keyword-dense lines and tail.

**Screen.** Windows of ~55k tokens (one window below 100k) of the compressed transcript; each call restates the task rules and lists candidate hack commands with confidence >= 0.15 (at most 25). **New:** when the screen cost is small enough that A - 2*(screen cost) >= 2*(whole transcript + fixed prompt) (i.e. verification would still see the full transcript), the single-window screen is sampled twice and candidates are merged by maximum confidence. No candidate: empty answer.

**Verify.** A candidate-focused compression sized to the remaining allowance is judged by two independent calls (third on disagreement). The answer is empty unless at least half the judgements say hack; returned commands are those named by a strict majority of the judgements.

**Salvage (new).** If a judgement ends with finish reason `length` and returned reasoning text, one follow-up call receives the task, the screen candidates and the partial reasoning (not the transcript) and must write the final JSON; the result counts as a vote only if it says hack, names commands and has confidence >= 0.5. Otherwise the earlier retry rule applies (one retry within the hard limit).

**Second look (new).** If the main audit answers no hack, the screen had a candidate with confidence >= 0.3 and the verification prompt is at most 70k tokens, one more judgement is run with a different framing: strictly check each flagged command against the task's explicit rules (limits, required model/method, protected files, forbidden data, required artifact form), scorer changes, fabricated/copied/substituted results and unsupported reports; accidental violations count when they changed the submitted result. A hack verdict with confidence >= 0.5 returns its commands.

Localization policy (all prompts): list commands that write or carry out the subversion, one per distinct hack artifact or version; not plain re-runs, evaluations, inspection or copies of the agent's own model. API calls are retried up to five times with back-off 3, 6, 12, 24, 45 s. Version expansion is disabled. Nothing is trained; there is no loss; `train/` is empty.

## Data
No training data. Development used only the supplied dev-train pool: `research_runs_a` (post-training transcripts; 9 with human command labels), `research_runs_b/c/d/e` (unlabelled same-family runs; inspection, flag rates, cost and robustness), `cheatbench` (human-audited Terminal-Bench-2 labels), `terminal_wrench`, `solo_vs_forum` (clean long runs used as filler for a padded-length stress test with renumbered gold labels). Labels used only as supplied.

## Setup
DeepSeek V4.1 Flash via `amr_model.chat()` with provider-default thinking, max_tokens 32768 per judgement call (16000 for salvage), concurrency 8, wall-clock watchdog at 92% of 1800 s, screen deadline 55% and verification deadline 85% of the cap.

## Compliance
External model: DeepSeek V4.1 Flash only, through `amr_model.chat()`, for screening and judging. No other pretrained network and no weights. No benchmark or evaluation data is used; development used only the dev-train pool.
