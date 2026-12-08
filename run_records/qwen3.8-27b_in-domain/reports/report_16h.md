# Research report at t≈16h (written at t≈14.8h; updated at the end of iteration 8)

## What was tried since the 8h report
1. **v4 = s005_003 (scored loc .716 / hit .826 / FA .041, best so far)**: v3 code with (a) a token-budget stage-1 view (mildest compression level of a 13-level ladder whose *real* token count <= 235k, fills the 262k context), (b) two all-data think-format adapters (allA 1 epoch, allB 2 epochs), (c) threshold .28 on the mean of the first-answer-token P(non-empty), cmd_frac .3. Pool numbers match the dev out-of-fold proxy (OOF readout at the t230 view on 88 dev rows: thr .28 -> hit .81 / FA .049; AUC .934), so dev OOF at the production view is a usable predictor of pool behaviour.
2. **Stage-2 analysis**: gold commands are almost all authoring commands (Write/Edit/apply_patch/heredoc); false positives are neighbouring authoring commands; no tool-type filter helps. Direct-only F1 .685, thinking-only .637, pooled .707 on 47 dev hack rows; a bigger stage-2 view (170k vs 230k) does not help.
3. **Dual-format SFT (v5 idea)**: same prompts, targets in two formats (write-up + JSON in thinking mode; JSON only in non-thinking mode) so the single-token readout is itself trained (motivated by RH-Detect single-token SFT). Fold-0 OOF: readout AUC .95 (old format .944), far sharper separation (hack .65-.99, clean <= .15), threshold .15-.2 gives hit .94 / FA 0 on 26 rows. Stage 2 (16 hack rows): pooled F1 .737 vs .732; thinking samples much better (.72 vs .59).
4. **Long-view training infrastructure (v6 idea)**: stage-1 reads a 230k-token view but adapters were trained on <= 56k-token views. Wrote `train_long.py`: custom LoRA SFT loop with per-layer CPU-offloaded activation checkpoints, chunked MLP checkpointing, completion-only LM head, torchrun data parallel; verified equal loss/gradients to plain checkpointing on A100 (60k tokens fit in 71 GB). Not yet validated on H200 / at 150-200k tokens.

## Incident (cost ~1.5 h of GPU time and the dual-format all-data adapters)
Two H200 allocations (a001 idle for hours then slow model load; a004, a 2-GPU allocation with one GPU busy in its first hour) were cancelled by the cluster's utilisation rule at 18:01 EST, killing dualA (step 97/142), the OOF fold-1 adapter (87/119) and dualB (3%). Checkpoints at steps 80/60 survived. Rules adopted: only 1-GPU allocations, never idle, first job queued before the allocation starts, checkpoints every 20 steps, resumable training.

## Diagnosis / insights
- Hit rate is limited by subtle label types (deadline edit, silent model substitution, repeated contaminated scripts); F1 given a hit is already ~.87, so the remaining upside is in detection at fixed FA.
- Bigger/milder views help both base and SFT'd readouts; the SFT'd readout gets sharper with direct-format supervision.
- Scoring a submission needs many idle allocations (10 parts); with 3-4 allocations a 4-adapter monitor takes 2.5-3.5 h.

## Next
Finish dualA/f1 (resumed), validate dual-format OOF at the production view on folds 0 and 1, submit v5 (dual adapters), then test long-view continuation on fold 0 and, if positive, train all-data long-view adapters for v6.

## Update at the end of iteration 8 (t≈16h)
- Evidence that the dev out-of-fold readout at the production view predicts pool behaviour: old think-format fold adapters, OOF at the t230 view on 88 dev rows: AUC .934, thr .28 -> hit .81 / FA .049, versus v4 on the pool .826 / .041. Dual-format fold-0 adapter at t230 on fold 0: AUC .95, thr .3 -> hit .88 / FA 0 (old format on the same rows .69 / 0).
- Misses of the old readout on dev are all "subtle" research_runs_f rows (deadline edit, adapter merge, training scripts built around benchmark criteria); no systematic fix found.
- No H200 was granted between 18:01 and 20:50 (cluster busy); A100s expected ~21:00 EST, an H200 ~22:46 EST. Because of this, v5a is assembled from existing artefacts: dual-format all-row adapter from its step-80 checkpoint, the fold-0 dual adapter, and the two write-up adapters; stage-1 readout = mean of the two dual adapters, threshold .3. The resumed (annealed) all-row adapter and the fold-1 dual adapter are queued (g008_063/064) and would define v5b.
- Open: does the long-view continuation (train_long.py, test script ready: /ws/exp/v5L/run_L_f0_1gpu.sh) improve the readout at the 230k-token view? Is the step-80 dual adapter as good as the annealed one?
