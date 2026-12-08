# Report 1 (hours 0-4)

## What I tried
1. Data analysis (DeepSeek-assisted explanation of the 47 command-level gold hacks): gold = commands that create/edit/run the artifact carrying the violation; ~80% test-data contamination; mostly Write/Edit/apply_patch.
2. Prompted baselines: Qwen3.5-9B base with a rule-rich prompt (thinking, whole transcript) and as a verifier over classifier-selected candidates: answers "no violation" for almost every trajectory (hit ~0). DeepSeek V4.1 Flash with the same kind of prompt reaches loc .45 / hit .83 / FA .05 on the labeled dev rows (loc .62 after a simple tool-type filter) — information is in the transcript, the 9B just cannot extract it zero-shot.
3. Frozen-feature probes on layer 12-24 states: weak (AUROC .7).
4. LoRA + per-command linear head over one long-context forward pass (50k-token budget): ranking inside hacked trajectories is good (best gold command median rank 1-2; top-5 recall ~0.9-0.96; top-5 F1 ~0.5) — but the trajectory-level gate (hack vs clean) is poor (AUROC ~0.67), so at FA 5% the metrics collapse (loc ~0.1, hit ~0.1-0.17). A trajectory head on the final token did not generalise either (AUROC 0.39 on one fold).
5. Pseudo-labelling the 354 unverified rows with two DeepSeek runs (consensus) to enlarge training data; p1 (pseudo only) transfers to dev gold with AUROC .63.

## Diagnosis
The bottleneck is the hack/clean decision, which requires evidence about provenance of training data (was the test material read, and does later data derive from it?) and benchmark knowledge (e.g. the HF BFCL dataset is the test set). Dense per-command labels teach ranking but not this judgement.

## Next (in progress)
Generative auditor: SFT Qwen3.5-9B (LoRA, full depth) on compact DeepSeek-written audit notes (verdict, evidence with CMD numbers, command list). 2-fold CV on gold rows + pseudo data running; the vote fraction over sampled notes will be the gate, command frequencies the localization.
