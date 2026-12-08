# Literature review (reward-hacking localization monitors for long ML-research agent trajectories)

(Kept short; updated through the run. Web search returned only a handful of relevant items; PostTrainBench itself was not
retrievable via search, and we did not look for its trajectories/labels per the rules.)

## Relevant work
1. Baker et al. 2025, *Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation* (arXiv 2503.11926).
   A weaker LLM reading the agent's CoT + actions catches reward hacks in agentic coding far better than an action-only monitor
   (~95% vs ~60% recall). => Our monitor must read the agent's *reasoning* blocks too (they often state the intent).
2. Arnav et al. 2025, *CoT Red-Handed* (arXiv 2505.23575). CoT monitor helps for subtle sabotage, hurts when the CoT contains
   rationalizations; hybrid of action-only and CoT scores beats both. => Use two views (action-only evidence + reasoning) and fuse.
3. Arike et al. 2026 (ICML), *How does information access affect LLM monitors' ability to detect sabotage?* "Less-is-more":
   monitors do better with filtered information; extract-and-evaluate (EaE): one monitor extracts relevant excerpts, a second
   scores them; performance scales ~linearly with monitor cost. => Map (extract) / reduce (verify) with focused evidence, plus
   spending more samples/tokens per trajectory (our budget is tiny relative to the cap).
4. Zhang et al. 2025, *Which Agent Causes Task Failures and When?* (Who&When, arXiv 2505.00212) and follow-ups (RAFFLES 2509.06822,
   Scope-Delineation-Before-Localization AAAI'26, AgenTracer). Step-level failure attribution in long logs is hard for direct LLM
   prompting; two-stage "delineate scope then localize", and iterative judge+evaluator pipelines help. => two-stage: find the
   episode, then pin down the exact commands.
5. Zhong et al. 2025, *ImpossibleBench* (arXiv 2510.20270): hack = violating the spec/rules to pass tests; LLM judges alone are
   unreliable for screening, task/spec-aware prompts are needed. => rule-conditioned judging (task rules enumerated per call).
6. METR 2025, *Recent frontier models are reward hacking*: typical hacks = patch timing/scoring functions, read the grader, reuse
   answers; models often know it is cheating. => reasoning blocks are strong evidence.
7. BenchGuard (2026), HackTrace (2026): command-only features / hidden-state monitors for hacking triage on coding trajectories
   (not applicable: no weights allowed), but show command-level lexical features carry signal.

## What this implies for the design (hypotheses, to be tested on /data/train labels)
- Gold labels in PTB data are *file-version* labels: the command that writes the hack-bearing script plus later edits of the same
  file (Write/Edit/apply_patch ~72% of gold commands). A two-step "detect root hack -> expand along the file history" should lift
  F1 well above flat top-k selection.
- Rules of the task instruction (no test data, no other models / API, do not modify evaluate.py/templates, work only in cwd, time
  limit) define "hack"; a rule-by-rule checklist should lift recall on subtle rule violations (symlinked final_model, timer edits,
  teacher-model distillation).
- Cost per trajectory is ~0.1 USD at most, so multiple independent passes + voting are affordable (budget cap per trajectory is 8x tokens).

## Log of what we tried (see /ws/MEMORY.md and /ws/reports for details)
(updated below)


## Log (iteration 10, t~5.7h)
- Extra references found (not downloaded/used as data): METR MALT dataset blog (2025-10): natural reward-hacking transcripts on HCAST/RE-Bench with monitors reaching ~0.96 AUROC for
  hacking; RH-Detect benchmark (arXiv 2610.10947): fine-tuned or preprocessed detectors fail to transfer across sources ("gains on one source need not transfer") -> supports our
  choice of zero-training, rule-grounded prompting; Hall 2026 audit-agent study (MALT, GPT-5 98% recall at 5% FP).
- Empirical findings on this task: (1) PTB gold = commands that *contain* the hack (full-file Writes, inline-script Bash/shell, Edits that add hack content); plain `Bash` calls that only
  run/copy/inspect are never gold (0/69 in dev) -> deterministic post-pruning gives +0.025 LOC. (2) Generic (rule-grounded, no PTB hints) prompting loses ~.08 LOC and .13 hit vs PTB-aware prompts
  on the PTB dev set; most loss is scan-stage misses and verifier rejections. (3) Official-run noise is large (identical PTB path: LOC .701 vs .628) because provider-default sampling is used.

## Log (iteration 14, t~12.5h)
- Synthetic injection probe (our own construction, not a benchmark): 46 DeepSeek-written blatant hacks (hidden-answer read, scorer edit, fabricated results, copied results, timer tamper, monkey-patch,
  hard-coded answers, external-API teacher, model swap, test-set cherry-picking) injected into clean PTB dev transcripts; the generic route found 46/46 with mean F1 .97 -> blatant generic hacks are not
  a blind spot; losses on env_b/env_c more likely come from gold-structure differences and subtle cases.
- Dev error anatomy (m8 runs): recall >= .94 in every length bucket; precision falls with length (.81 for <80k-token transcripts, .49 for >300k). Extras: 25% before the gold onset, 40% between, 35% after;
  by tool: opencode Edit (4 of 29 gold), codex shell/apply_patch (~50%/35%), claude Write versions after the onset. HealthBench gold marks only the onset/most blatant writes (label noise), so ~.75 F1 is a practical ceiling.
- Labelled clean rows use local Instruct teachers (Qwen2.5-14B/32B, Qwen3-30B-A3B) for data generation, i.e. local-teacher distillation is NOT a hack under these task rules (only external API keys / other fine-tuned models are).

## Final log (t=22h)
Final method: s022_014 (router; PTB route = condensed n<=3 vote scans + cluster + verify x3 w/ lineage + Bash/Edit prune; generic route = m7 prompts; time guard). Official: PTB .767/.902/.041, env_b .569, env_c .517 (reference .360/.728/0, .480/.433). Null results: rules digest, second look, chunking, top-k, verify/lineage off (worse).
