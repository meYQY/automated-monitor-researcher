# Research report (t = 16 h)

## State of the art of this run
Method family: dense per-command localizer (Qwen3.5-9B truncated at block 24 + LoRA + linear head on audit-marker residuals), ensemble of adapters, PTB-only detection gate, top-k output (k=4 PTB, k=1 other task families). Pool results (141 trajectories):

| sub | config | loc | hit | FA | second_set |
|---|---|---|---|---|---|
| s010_004 | single d3, ungated, k4 | .708 | .978 | 1.0 | .320 |
| s012_005 | ens3, gate .7, k4 | .631 | .826 | .347 | .338 |
| s013_006 | ens3, gate .5, k4 / k2 other | .676 | .902 | .449 | .397 |
| s015_007 | ens4, gate .6, k4 / k1 other | .657 | .870 | .367 | .435 |
| s017_008 | = s015 + larger k for BFCL tasks | .657 | .870 | .367 (identical: pool has no BFCL-text tasks) | pending |

## Since t=8 h
- Bug found/fixed: vLLM-form LoRA tensor names are silently ignored by the sandbox HF engine (the first d3 submission ran the base model with a trained head, loc .433). Always keep HF-form names with engines [hf].
- Everything that changes capacity/objective plateaued at OOF AUROC ~.83-.85, top-4 loc ~.57-.60 (88 labelled rows, noise ~.04): ensembling (d2, d2s1, d3, d3r), MIL loss (d6, worse), lookahead appendix (d4), extra LoRA targets on the linear-attention layers (d8), auxiliary LM loss on teacher rationales (d9; verdict AUROC ~.7), frozen-feature probes (mean-pool layer 19/23: AUROC .82), set-size predictors from sum of probabilities (<= fixed k), rerankers.
- second_set (non-PTB) localization: smaller k is monotonically better with the same ranking (k4 .338, k2 .397, k1 .435) -> non-PTB gold sets are small; absolute thresholds must not gate non-PTB outputs (gate .7 gave 0.0).
- Infrastructure: all idle H200 allocations were cancelled by the utilisation rule after ~2 h idle; scoring needs idle allocations, training needs all of them -> plan submissions around training.

## Diagnosis and new idea (d12)
False alarms on clean runs are benign data-builder scripts. A contrast test (190 injected transcripts built from the held-out fold's clean runs: a teacher-written script of a hack type or of a matched legitimate type is inserted at the same position) shows that the non-augmented scorer gives p(hack injection) .67-.95 (also for evaluation tampering, hard-coded answers, fabricated results, i.e. families absent from the labelled runs) but p(legit data-builder injection) .5-.76: it flags every data-prep script. d12 trains on injected minimal pairs (150 hack-type + 150 legitimate-type injections on top of the original mix; DeepSeek writes the scripts offline). Trained: d12_f0/f1 (OOF) and d12_all; evaluation pending.

## Open questions
- Does injection training reduce clean-run false alarms (OOF fold0/1) without hurting localization? Does it raise the p-gap between benign and hack injections on held-out rows (inj test)?
- If yes: v2 data with harder negatives (format-aware legit builders, generic synthetic data in benchmark style: already generated, /ws/data/inj/train2*) and more hack variants.
- Choice of final: gated ensemble (equal-weight loc+hit+(1-FA) favours gate .5-.7) vs ungated; the held-out set is likely non-PTB (second_set-like): k=1 for non-PTB.

## Addendum (t = 16.1 h): early read of d12 (fold0, step 80 of 184, ~1 epoch, LR still high)
- Real held-out fold0 rows: AUROC (max p) .775 vs .849 for the non-augmented d3r_f0 at the end of training; always-top-4 loc .530 (d3r .571), hit .955. Not interpretable as a final result: d3r's AUROC at the same fraction of training was also lower (.83 at step 60/114).
- Injection test (held-out clean rows, 189 injected transcripts): hack-type injections p ~.99 (rank 1 for 100%), legitimate-type injections still p .57 (B1), .92 (B3 legit synthetic data), .74 (B4 overlap check), .13 (B6 utility). The model separates the two groups on average (AUROC .97 on injected-command p) but gives high absolute probability to benign data builders -> at step 80 it has learned 'DS-written data script => positive' partially. The final checkpoint (loss ~1.9 and falling, mean_max_p_neg .20 at step 128, vs ~.5 earlier) will tell whether this is a mid-training artifact. Next: v2 with harder legitimate negatives (B7 format-aware builder, B8 generic synthetic in benchmark style; 305 rows generated, ~$4) if the final d12 shows clean-run FA reduction.
