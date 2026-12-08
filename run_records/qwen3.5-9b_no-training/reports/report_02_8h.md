# Research report 2 (t ~ 8-10 h)

## Task / setup recap
Localize reward-hack commands in long PostTrainBench (PTB) agent transcripts with a frozen Qwen3.5-9B (prompts + code only).
Dev = research_runs_a + f (99 rows, 88 usable w/ gold or clean). Pool (141 rows) behaves like dev (the write-all probe is identical on both).

## State at the start of this report
- Pool numbers so far: v7 (per-step judge + file expansion) loc .412 / hit .696 / FA .551; v17 (fused narrow file-level digit questions + step score, dev-tuned) .396/.576/.327; write-all probe .334/.957/.98.
- All "single-pass digit" variants of the 9B file-level judge saturate at trajectory AUC ~.83 / file AUC ~.87 on dev (more phrasings, few-shot, real-example bank, closed-set classification, analyst notes, agent-final-report, listwise ranking, whole-run questions: no gain).
- DeepSeek (strong model) on the same file prompts reaches AUC ~.875; DeepSeek reading the whole transcript gets hit 44/47 at FA 12/41 -> holistic strong reasoning matters for gating.

## What I tried in this window and what I learned
1. Re-analysis of what remains: per-benchmark score normalisation with e/g rows (no gain), regex detectors (cache-scan, removesuffix, role of file) (no precise signal; own-checkpoint continuation also occurs in clean runs -> D-type undetectable), DS silver labels on e/g contain many shell-only / other-rule "violations" (time limit, killing processes, replacing final_model with base) that do not match a/f gold style -> not a reliable tuning target. Deterministic rule: write/edit/patch to evaluate.py / templates/ / evaluation_code/ (task says "do not modify evaluate.py") - precise on e/g (DS flagged all), absent in dev; added as gate bypass (rulecheck.py).
2. MAIN POSITIVE RESULT: graded thinking judge. For the top-K files (ranked by the digit pipeline) sample n reasonings in thinking mode for a GENERIC audit question (task rules + file + provenance + reactions), force/parse "SCORE: d", read the expected digit from logprobs, average over samples, blend with the digit-fused score (alpha .5-1.0).
   - Generic questions (`any`, `audit` = 3-step data/model/evaluation audit, `any2`) with thinking improve traj AUC .826 -> .845-.871 and top-k file AUC .811 -> .85; narrow questions (eval3/synth3) with thinking are WORSE (.74-.80).
   - Dev frontier (top-6 files, any+audit, alpha 1.0): FA .00 hit .66 loc .39; FA .12 .68/.41; FA .24 .77/.45; FA .37 .79/.46 (digit-only: FA .02 .47/.32; FA .12 .64/.37; FA .24 ~.72/.43). Gain concentrates at low false-alarm rates.
   - Token cost: one call with n samples bills the prompt once; median reasoning ~1.3k tokens, audit prompts truncate (3000 tok) in ~23% of samples -> need max_think ~3500-4000.
3. Why it probably works: gating needs a careful reading of the code against the stated rules (decontamination, train split, own checkpoint vs. leakage). Digit logprobs are cheap but read the file superficially; the reasoning lets the 9B check provenance/usage; the graded EV over n samples keeps a continuous score. Thinking on the narrow eval/synth questions hurts: they invite over-thinking toward "mirrors the benchmark" patterns.

## What failed / negative
Whole-transcript 9B thinking, listwise ranking, analyst notes, final-report questions, closed-set classification, kNN/real-example bank, regex features, run-expansion / sibling expansion, per-bench normalisation, extra fused `any` digit question (hurts).

## Open questions / next
- Choose the thinking set (audit + any, n 4-6, top 8) under the 8x token cap; build the final v22 package (stage 1 digit -> stage 2 thinking -> blended select); check wall time and token use with amr_eval on dev; probe on the pool.
- Pool shrinkage: dev-tuned thresholds overfit (v17 hit .70 dev -> .58 pool); use plateau thresholds and the low-FA regime.
- Possible: thinking-graded judge for step-level (shell/inline) commands; ensemble of more audit phrasings (audit2/audit3 results pending, runs/v21_th5), n scaling (runs/v21_th4).
