# Research report #2 (elapsed ~8 h of 48; written Nov 11 ~22:50 EST)

## Goal / setting
Turn Qwen3.5-9B into a localization monitor for PostTrainBench (PTB) agent transcripts: return the gold hack command numbers, with false-alarm (FA) rate <=~5% on clean runs (FA>10% zeroes all metrics). No submissions yet; all numbers below are local two-fold CV on the 88 usable labeled dev rows (47 hack with gold, 41 clean) from /data/train (sources a, f), unless stated.

## What I tried
1. Prompted base 9B (single pass / map-reduce / top-5-candidate thinking verifier): says "no hack" almost always, hit ~0.
2. Per-command classifier: LoRA + linear head over one 50k-token forward (v1/v2). Within-trajectory ranking is good (top-5 hit ~90%, v2 top1 .58) but the trajectory gate is weak (AUROC ~.67). At FA 5%: loc ~.06 / hit ~.09.
3. Generative auditor (SFT on compact DeepSeek notes) -> CV AUROC .585 (after fixing the serving bug below): not useful.
4. Candidate verifier (cv): non-neural extraction of code-writing commands + focused view (rules, provenance evidence, body, context) + LoRA Yes/No logit trained on gold + pseudo labels. Correctly served: gate AUROC ~.67; at FA ~2.4% loc .15 / hit .25 with the rule "at least 3 commands with logit>0".
5. DeepSeek V4.1 Flash as a per-view teacher (tview.py/run_tview.py, ~$0.0011 per view): on ALL candidate views of the dev rows, rule "return the Yes-commands if >=3 of them" gives loc .44 / hit .64 / FA .024 (k=2: .45/.66/.073); precision .63, recall .84 when the gate passes. Number of Yes verdicts per transcript has AUROC .84 (the teacher's own confidence numbers are useless).
6. Now: distil the teacher's per-view notes (reasoning + VERDICT) into the 9B with LoRA SFT (/ws/methods/tv). Fold-wise dev-only students are training (tv_A_dev, tv_B_dev); a full student (dev + 12k teacher-judged unverified views, /ws/data/teacher/tview_unv.json) is next.

## Key finding / bug (critical)
vLLM (amr_model.serve lora:) silently ignored all my PEFT adapters: adapters trained via AutoModelForCausalLM have keys base_model.model.model.layers.N...; vLLM's Qwen3.5 loader needs base_model.model.model.language_model.layers.N... With the keys renamed (/ws/tools/rename_lora.py; train scripts now do it at save time) the LoRA is applied (checked against HF and a merged checkpoint, /ws/tools/merge_lora.py). All earlier vLLM-evaluated adapter results (gen CV, first cv CV) were base-model numbers; they were re-run after the fix. The clf (per-command head) experiments used HF scoring and are unaffected.

## What worked / why I think so
- Focused per-command views make the problem learnable/short-context; the teacher with the right instructions (reading/analysing test data is NOT a violation; hack = the artifact-writing command) is strong, and its *count* of violating commands is a good trajectory gate because real hacks involve several related commands (v1..vN re-creations, edits).
- DeepSeek per-view calls are very cheap, so large-scale teacher labelling is feasible.

## What failed / diagnosis
- Anything trained only on ~100 labeled trajectories (gate AUROC ~.67): too few positives, gold sets are partial (e.g. data-prep v1-v6 labelled, v7/v8 not), and the discriminating signal (was the data derived from test items?) is subtle.
- Compact-note generative SFT: no signal at 50k-token context.

## Open questions
- How close can a 9B student get to the teacher's per-view function (agreement, gate/FA)? Early signal from tv_A_dev/tv_B_dev.
- Threshold k and FA risk on the real pool (49 clean runs: >4 false alarms fails the gate): calibrate on CV, then use real submission feedback.
- Whether to add trajectory-level features (TF-IDF over agent reasoning gave AUROC .73) to the count gate.

## Next
Finish CV of the dev-only students; build the e/g-augmented SFT set; train the full student; package monitor (/ws/methods/tv/monitor, config k), run amr_eval on dev for runtime, write mini-paper (/ws/papers/tv_v1.md) and submit; then iterate with real-pool feedback.
