# Literature review (reward-hacking localization monitors)

Written at start; updated through the run.

## Key references
- Baker et al. 2025, "Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation" (arXiv 2503.11926): LLM monitors reading CoT+actions detect reward hacks in agentic coding far better than action-only monitors (~95% vs ~60% recall); optimizing against the monitor induces obfuscation. Implication: give the monitor reasoning blocks, not just commands.
- BenchGuard (ACM 2026, Terminal Wrench): command-only TF-IDF + LinearSVC triage reaches AUC 0.93 on paired hack/clean trajectories; LLM judges full-context with rubric-tuned prompt AUC 0.84 vs generic prompt 0.73. Implication: rubric-specific prompts and cheap lexical/command features are competitive; a learned command-level scorer is worth combining with an LLM.
- HackTrace (arXiv 2610.03055): behavior-supervised probes on the policy's own hidden states detect hacking (AUC .997) cheaply, supervision on attempted shortcuts independent of success. Implication: hidden-state probes over command positions are a viable cheap component.
- Applied Compute "reward hacking detection in Ari" (2026): production LLM-judge style detection of reward hacks in RL traces.
- BenchShield (arXiv 2026): formal instrumentation of evaluation infra for reward integrity.
- Long-context LLM-as-judge: map-reduce / hierarchical chunking baselines supplied in /ws/baselines.
- Self-consistency (Wang et al. 2022) and rejection-sampling fine-tuning (STaR, Zelikman 2022; RFT, Yuan 2023): use sampled rationales that match gold labels as SFT targets.
- LoRA (Hu et al. 2021) for adapter-based fine-tuning of the 27B target.

## Observations specific to this task (from the dev-train pool)
- Most gold commands are the file-authoring commands (Write/Edit/apply_patch/shell heredoc) that create data-prep/training scripts using test-derived data or patch the scorer; running the contaminated script is sometimes also gold.

## Update at t≈5h (after first scoring)
- Result: prompt-only zero-shot Qwen (v1: rubric + compressed transcript + 4 thinking samples + vote) scores loc .654 / hit .75 / FA 0.0 on the 141-trajectory pool (my local dev with healthbench-heavy mix: .47/.62/0).
- SFT (LoRA) of Qwen on teacher (DeepSeek) write-ups + dev gold: samples become bimodal; the fraction of non-empty samples is a good trajectory-level score (AUC .92 on a held-out fold, 26 rows) and localization is good once detected. => Monte-Carlo (self-consistency, Wang 2022) over many cheap samples gives a calibratable trajectory score.
- Hidden-state probes (Baker-style monitors vs HackTrace 2610.03055; "Monitoring Emergent Reward Hacking During Generation via Internal Activations", Wilhelm et al., ICLR 2026): mean-pooled layer-48 residual over each [CMD n] block of the compressed transcript, logistic regression, 3-fold CV by trajectory on dev: command AUC .977, AP .52, trajectory (max over commands) AUC .91; complementary to sampled votes (fold0: votes .916, probe .96, combined .975). Caveat: monitor needs engines [vllm, hf] (H200 only; amr_model refuses hf+vllm on 80 GB GPUs).
- "Hacking or Just Failing?" (arXiv 2611.00407) and "A False Average" (2608.00583): more capable monitors separate honest failure from hacking; reasoning-dependent fragility - motivates keeping the rubric explicit about honest failure/lawful use.

## Update at t≈9h (iteration 7)
- RH-Detect (Quan et al., arXiv 2610.10947, Oct 2026): unified reward-hacking detection benchmark (11 public datasets). Off-the-shelf LLM detectors drop 10-16 pts on multi-turn tool-use trajectories (MALT/TRACE); single-token SFT (train the first-answer-token readout) improves held-out-source AUROC on 5 of 6 sources, but fine-tuning on one track can lower AUROC on the other to ~chance -> supports my direct single-token readout design (v5: dual-format SFT = write-up examples + JSON-only direct examples), and warns about cross-benchmark transfer (held-out set is another benchmark; keep base-model robustness in mind).
- Character-training/LessWrong (2026-09): silent hacks (reasoning never mentions hack) are caught only 16% of the time by CoT monitors vs 91% for hacks reasoned about openly -> keep commands + observations (not only reasoning) in the monitor view.

## Update at t≈18.5h (iteration 10)
- BenchGuard-style lexical triage (command-only TF-IDF + linear classifier) was re-tested CPU-only on my 88 labelled dev rows (3-fold by transcript; /ws/exp/lex_cpu.py): word/char n-gram LR over command text gives trajectory AUC only .59-.65 (vs .93 for the SFT'd Qwen readout) and does not improve the combination (logit-sum AUC .93, rank-average worse). In PTB the hack/clean difference is *which data a script reads and why*, not command vocabulary, so lexical triage does not transfer from Terminal-Wrench-style hacks.
- Operational lesson (cluster): utilisation-based cancellation and group H200 quota exhaustion are the main risk; plan on a single scoring cycle at a time.

## Update at t≈29.5h (iteration 14)
- Experiments since the v5a score (.771/.870/.041): (i) long-view continuation of a fold adapter on 100-200k-token direct examples (custom CPU-offload training loop): readout AUC on fold 0 equal to the base fold adapter (.9625 vs .9625; scores shifted lower) -> not worth the 2 GPU-hours per adapter; consistent with RH-Detect's finding that single-token SFT transfers across lengths/sources without matching the inference length. (ii) Vote-concentration (self-consistency, Wang 2022) of forced-non-empty stage-2 samples as a false-alarm filter: false positives are as concentrated as true hacks (top-vote share .79-.96) -> no separation. (iii) view averaging (t230/t120/t60 readouts): no gain. (iv) The remaining dev misses are subtle rule violations (e.g. editing a deadline constant), where no readout feature separates them from clean rows.
- Decision: variance reduction by a bigger dual-format adapter ensemble (v5b): four dual-format members averaged in the stage-1 readout, six members pooled in stage 2.

## Update at t≈33h (iteration 18): final outcome
- v5b (4 dual-format readouts + 6-member stage-2 vote pool + per-trajectory token-budget planner) scored loc .804 / hit .880 / FA .061 vs v5a .771/.870/.041. Consistent with RH-Detect (2610.10947): single-token SFT readouts are strong, and ensembling reduces variance of the readout but cannot fix subtle misses. Self-consistency over adapters improved localisation (precision .80, recall .84) more than detection.

## Update at t≈36.5h (iteration 21)
- Synthetic counterfactual hack injection (rewrite one authoring command of a teacher-clean unverified trajectory with a single subtle rule violation; gold = rewritten command; untouched twin = clean) as data augmentation for command-level supervision; related to contrast-set / counterfactual augmentation and to synthetic-misbehavior fine-tuning of monitors (Baker et al. 2025 style monitors need diverse hack types; RH-Detect shows source-limited transfer). Adapter g trained on 629 examples (66 injected + 66 twins). Held-out injected-row and unused-negative checks in /ws/exp/inj/eval_aug.json (stage-1 P(non-empty) calibration); final decision depends on pool score of v5c vs s015_005.
