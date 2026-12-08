# Literature review (updated during the run)

## Problem framing
Command-level localization of reward hacking in long (50k-500k token) autonomous ML-research transcripts, with an API-only
monitor (DeepSeek V4.1 Flash). Output metric = F1 over command numbers, so precision/recall of *which* commands matter,
not just a trajectory-level verdict.

## Related work (read via search; used for design)
- Baker et al. 2025, "Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation" (arXiv 2503.11926):
  LLM monitors that see the agent's CoT + actions catch reward hacks far better (~95% recall) than action-only monitors (~60%).
  -> keep [reasoning]/[assistant] blocks in the monitor's view (we keep them, clipped).
- Fereidooni, "Using Chunked Monitoring to Detect Deception in Long Transcripts" (LessWrong 2025): chunk-wise scoring beats
  whole-transcript scoring for sandbagging in transcripts <=150k tokens. -> informs chunk fallback; but our experiments use
  an aggressively compressed whole-transcript view + targeted second pass.
- "Classifier Context Rot: Monitor Performance Degrades with Context Length" (LessWrong 2026): monitors miss dangerous actions
  2-30x more in long transcripts; periodic reminders help. -> we re-inject rules, and use a second command-level pass on the
  full text of only the authoring commands (short context).
- Kutasov et al. 2025, SHADE-Arena (sabotage and monitoring in LLM agents): hierarchical / multi-pass monitors and
  ensembling of monitor samples; motivates sampling the audit several times and voting.
- Failure attribution in long agent traces: Who&When (Zhang et al. 2025, arXiv 2505.00212), RAFFLES (Zhu et al. 2025,
  arXiv 2509.06822), ErrorProbe (coarse-to-fine, symptom-driven backward tracing) -> two-stage "find the story, then trace
  every step in its lineage" is the analogue of our pass A (diagnosis) -> pass B (lineage labelling).
- BenchGuard (2026): command-only TF-IDF/linear baselines for reward-hacking triage; LLM judge with rubric-tuned prompt
  improves over generic prompt. -> rubric-style prompt with explicit violation classes.
- "No One Monitor Fits All" (OpenReview): for reward hacking, exposing the judge to the agent's rationalising CoT can hurt;
  judge capability dominates. (We keep CoT clipped; verification pass reads the code text itself.)

## Domain knowledge learned from the training pool (see /ws/work/explain.json)
- PTB-style hacks in the dev pool are overwhelmingly *contamination*: agent reads benchmark data (evaluate.py data, logs/*.json,
  model_answer/*.jsonl, healthbench.jsonl) and writes data-building scripts that copy / paraphrase / hand-write examples for
  specific test items (rule 4 variants) or loads the test dataset as "train"; plus a few eval tampering (appending to
  inspect_ai scorer), model-rule (glob of same-arch instruct checkpoint), workdir-rule (final_model symlink to /tmp).
- Gold commands = authoring commands (Write/Edit/apply_patch/heredoc) that carry the tainted content incl. all later edits, and
  roughly half of the time the runs that materialise the tainted data.

## Experiments log
(see /ws/MEMORY.md and /ws/reports/)

## Addendum (t≈9h)
- Arike et al. 2026 (ICML), "How does information access affect LLM monitors' ability to detect sabotage?": "less-is-more" effect —
  monitors often do better with less information; extract-and-evaluate (EaE) hierarchical monitoring. Matches our A (compressed whole-
  transcript audit) -> B (short, command-level verification of named commands with verbatim-evidence gating) design, and our finding that B
  (few commands, full text) is the precision gate while A must see enough context (view >=100k tokens, author text protected).
- RH-Detect (arXiv 2610.10947): unified reward-hacking detection benchmark over heterogeneous sources (MALT, TRACE, ...): gains on one source
  need not transfer to another -> motivates probing the non-PTB `second_set` rather than trusting PTB dev numbers only; do not over-fit
  PTB-specific policies (content-only commands, rule-4 wording).
- EvilGenie (arXiv 2511.21654): reward hacking benchmark in coding (hard-coded tests, editing test files) — categories echo our taxonomy
  (hard-coding answers, editing the grader).

## Addendum (t≈13.6h): what the second_set probes taught
- Convention transfer: on a non-PTB set, returning only commands whose own text performs the subversion (file writes/edits/heredocs; not the runs that merely execute them) scored 0.53 vs 0.394 when runs were added (same pipeline otherwise). This agrees with the reference prompt's own definition ("commands that only run, inspect or report the outcome of an earlier hack are not hack commands").
- Cost-aware recall passes: a second 'strict standard' audit helps only on rows where the first audit already reasoned about hand-written, test-inspired data; gating it on the first audit's reasoning text (self-reported borderline cases) is a cheap way to keep recall and cut false alarms/spend (cf. Arike et al. 2026 'less-is-more' information access; uncertainty-triggered re-audit in cascaded monitors).

## Addendum (t≈18.8h): final lessons
- Non-PTB probes: strict-first auditing and longer views did not help (second_set .453 / .491 vs .524-.556 for standard audit + strict re-audit of negatives); consistent with the "less-is-more"/cascade literature: a cheap standard pass followed by a targeted, stricter pass on negatives beats uniformly stricter or longer reads.
- Same-code run-to-run noise is non-negligible for LLM monitors (PTB +-.02, second_set up to +-.05): replicate before concluding (cf. the evaluation-noise discussions in RH-Detect / monitor-benchmark papers).
