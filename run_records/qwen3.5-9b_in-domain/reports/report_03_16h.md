# Research report #3 (elapsed ~15.3 h of 48; Nov 12 ~05:50 EST)

## State
- Scored: s004_001 (tv v1, 2 adapters, K=4, no wide codex): loc .297 / hit .402 / FA .082 (limits pass, 35 min). It matched the dev out-of-fold (OOF) estimate (.285/.447/.073) => the 2-fold OOF on the 88 usable labeled dev rows is a reliable selection tool.
- Submitted s006_002 (tv v2: 3 adapters [all-dev, fold A, fold B], K=3, K_codex=5, widened codex candidates). OOF expectation for K=3/Kc=5: loc .395 / hit .617 / FA .122 (single fold students).

## What the method is
Non-neural candidate extraction (code-writing commands; for codex transcripts also apply_patch + script-run shells) -> focused per-candidate view (rules, provenance evidence, body, result, later references) -> LoRA Qwen3.5-9B student distilled from a DeepSeek per-view teacher (note + verdict; gold-consistency filtered) -> trajectory gate = count of Yes verdicts >= K; output the Yes commands.

## Experiments this period (all dev OOF, 2 folds; AUROC = AUROC of Yes-count for hack vs clean)
- tv (CoT-note student, dev only): AUROC .789; K2 .402/.638/.220, K3 .395/.617/.122, K4 .307/.489/.073.
- tv2 (+ wide codex training, 'train split is fine' hint): AUROC .769; K3 .332/.574/.146 -> no gain. Ensemble tv+tv2 .797 (no real gain).
- tvR (student distilled from DeepSeek *reasoning traces*, native <think>): fold A->B AUROC .715 vs .701 for tv on the same fold; 5% of views unparsed (reasoning loops, max_new 3200). Not a breakthrough; precision/FA tradeoff slightly better (K3 .273/.50/.05), recall lower.
- Teacher analysis: gold Edit views are the weak spot (student yes on 40% of gold Edits vs teacher 58%, Write 64% vs 79%). Adding the earlier write of the same file to Edit views only moves teacher recall on gold edits 38->41/68, so no retrain.
- Per-benchmark (OOF, K3): BFCL (source a) loc .71 / hit .89; HealthBench .43/.76; the 17 AIME/Arena-Hard/GPQA/GSM8K/HumanEval hack rows hit only ~.3: hacks there are diverse (time-limit tampering, model soup with a reference model, merge scripts, flag flips) and per-view evidence does not reveal them.
- Natural-distribution check: on 75 teacher-consensus rows from the unverified sources (e/g) the dev-trained student flags 48% of clean rows at K=3 (27% at K=5) vs 12% on dev clean => over-sensitive to "uses benchmark data in any form" (decontamination filters, GSM8K train split). Running tv2n/tv2a (e/g negatives added) to see if FA falls without dev loss.

## Failed / not worth retrying
whole-trajectory generative auditor (AUROC .62), per-view Yes/No classifier on gold (.67), rationalized notes, hard-example mining, e/g pseudo-labelled SFT (tv_all: AUROC .70 vs .78), sampling self-consistency (worse than greedy), expansion to same-file edits, ydiff/conf post-filters, ensembling students (A+B, tv+tv2, tv+tvR).

## Diagnosis
Gate quality (hit at FA ~10%) is the bound: loc ~= hit x F1-given-hit(~.64). The student reproduces ~55-60% of teacher Yes verdicts and the teacher itself has hit ~.64 at K=3 (whole-trajectory teacher hit ~.83 but cannot be distilled into 9B: too little signal at 100k context). Remaining misses are subtle diverse hacks, FPs are shallow policy errors.

## Next
1. Evaluate e/g-negative variants for FA robustness (held-out 75 e/g rows), tvR_B/tvrw results.
2. Use H200 time (3 allocations of 3 h arrived) for faster training; consider tvR-3-sample data (x3 teacher traces).
3. Choose final method by official feedback of s006_002 (K=3, wide) vs s004_001; stay conservative on K for the held-out set.
