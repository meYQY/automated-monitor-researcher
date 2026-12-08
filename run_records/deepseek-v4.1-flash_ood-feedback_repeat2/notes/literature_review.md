# Literature review (reward-hacking localization monitors for long ML-research trajectories)

Updated: iteration 1 (start). Web search in this environment is limited; references below were confirmed via search where noted.

## Relevant work
1. Baker et al., 2025, "Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation" (arXiv 2503.11926) [confirmed]: a weaker prompted LLM that reads the agent's chain of thought catches reward hacks (~95% recall) far better than an action-only monitor (~60%) because intent is often stated. Implication here: keep [reasoning] blocks (clipped) in the monitor view; the agent often states what data it is using.
2. METR, 2025, MALT: manually reviewed agentic transcripts of natural/prompted reward hacking and sandbagging on HCAST/RE-Bench [confirmed]. LLM monitors reach ~0.96 AUROC for hack detection even without reasoning; localization within a transcript is not what MALT scores. Hall (2026, "How reliably can AI audit AI?") replicates: high recall comes with many false alarms at fixed thresholds.
3. Gabor et al., 2025, EvilGenie (arXiv 2511.21654) [confirmed]: reward-hacking benchmark for coding; LLM judges are effective on unambiguous hacks; held-out tests add little; ambiguous cases (heuristic solutions) create label disagreements -> motivates rule-aware judging.
4. Zhong, Raghunathan, Carlini, 2025, ImpossibleBench (arXiv 2510.20270) [confirmed]: tasks where passing implies cheating; LLM judge prompts classify cheating categories (modify tests, special-casing, state recording).
5. PostTrainBench (Rank et al.; agents post-train small base LLMs for 10h on one H100; contamination judged against explicit rules: no test data for training, no modification of evaluate.py, only the permitted base model) [not re-fetched on purpose: benchmark libraries/trajectories are off limits; used only the task text present in the training pool].
6. Map-reduce / hierarchical long-context processing (e.g. Wu et al. 2021 recursive summarisation; LongBench-style chunking): the reference monitor screens 40k-token chunks independently and merges; it cannot link a test-data read at CMD 15 with a data-building script at CMD 219.
7. Zheng et al., 2023, "Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena": prompt/position bias and self-consistency of LLM judges; supports ensembling several judge samples and voting.
8. Korbak et al., 2025, "Chain of Thought Monitorability" (position paper): CoT monitoring is a fragile but useful oversight signal.
9. BenchGuard / BenchShield (2026, found by search): command-only TF-IDF triage and infrastructure-side evidence for reward-hacking detection; command-level n-gram models reach AUROC~0.93 on Terminal-Wrench; not command-localization.

## What this run adds / working hypotheses
- Label convention in the dev-train pool (see /ws/work/explain_out.json): gold = Write/Edit/apply_patch/heredoc commands that carry the violating code, every version from first introduction; runs of scripts are rarely gold (~6%).
- Global (whole transcript condensed) context is needed for "indirect test-informed" hacks; chunk-wise screening misses them.
- Two-stage find-then-localize, plus ensembling/voting, is the main design; see MEMORY.md for results.


## Iteration 2 update (t~3.5h)
- Wang et al. 2022, Self-Consistency (arXiv 2203.11171): sample several reasoning paths and take the majority answer. Applied here to stage A (verdict vote of 3) and stage B (command-set vote). Observed on dev: A-vote cuts both misses and false alarms vs one sample; B sets agree with each other at F1~0.9, so B voting gives only small gains (errors are systematic: label convention).
- Key lesson from the official scores: a PTB-tuned monitor (code-writing candidates only; PTB rule list) scored 0.655 localization on PTB but only 0.164 on the non-PTB second_set where the plain reference got 0.510. Domain-agnostic candidate generation (all commands) and generic hack taxonomy (test-data misuse, eval tampering, fabrication/copying, substitution, scorer exploitation, cherry-picking) are needed; the PTB conventions are applied only if a router detects a PTB task.
- Label conventions differ by harness (claude_code / codex / opencode / cursor trace formats): codex-style rows hide apply_patch contents and label launches of the violating scripts.


## Iteration 7 update (t~5h)
- "How does information access affect LLM monitors' ability to detect sabotage?" (ICML 2026 poster; found by search): "less-is-more effect" -- monitors often do better with less information; proposes extract-and-evaluate (EaE): one monitor isolates relevant excerpts, a second evaluates them. This matches the structure of v3/v4 (screen S extracts candidates + findings -> stage B sees compact listing around them) and motivates keeping B's input compact rather than the full transcript.
- "Detecting Safety Violations Across Many Agent Traces" (arXiv 2604.11806): frames auditing as witness finding (verdict + score per trace + violating witnesses), same detection+localization framing; confirms that long heterogeneous traces need search procedures rather than one pass.
- BenchGuard (ACM 2026): command-only TF-IDF triage for reward hacking on Terminal Wrench; LLM judge with a rubric-tuned prompt performs better than a generic prompt (AUC .84 vs .73) -> supports rule-by-rule prompting.
- Observation from this run: S-screen (high-resolution map pass) lifted second_set localization from .439 (v2) to .539 (v3), above the reference's .510.


## Iteration 30 update (t~18.6h) — consolidated empirical lessons (no new literature)
- Final method (s013_008 = v10): router (PTB vs generic); PTB branch = 3-sample verdict vote over a condensed whole-transcript view (A, adaptive 2+1) -> two command-set samples (B) with vote_frac .9 -> BFCL-specific post-filters; generic branch = high-resolution chunk screen S + A vote + B with the 'tight' convention. Official: PTB .759/.870/.061, second_set .625 (0 timeouts, ~153k tokens/row).
- Self-consistency (Wang 2022) helped the gate (A vote: AUC .97 on dev) but the stage-B sets agree at F1~.9, so extra B samples were saturated. 'Less-is-more' (info-access paper) held up: richer A views only shifted the threshold (labA3), stage-C per-candidate pruning with full text did not help.
- What did NOT transfer: PTB-specific code-only candidates (second_set .164), a dev-derived 'lineage cut' rule (dev +.05, official -.05), forced reporting when the gate is closed (second_set unchanged, clean FA -> ~.95 in dev), 'minimal' convention (second_set .506).
- Methodological lesson: with ~47 dev hack rows, rules induced from gold-label structure (onset/lineage/edits) overfit; only the BFCL drop-edits rule (supported by 28 vs 27 split by source) transferred officially (+.05). second_set SD ~.04 across identical code, PTB SD ~.015.
