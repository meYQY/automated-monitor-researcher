# Final research report (written t ~ 33 h; supersedes report_t32h/t33h)

## Method (submission s030_020 = FINAL)
Dense per-command localizer ensemble. Qwen3.5-9B is run on the whole (compressed) transcript once per member; LoRA on the lowest 24 blocks; at an "audit" marker after every command and after its tool result a linear head on the RMS-normed block-24 residual outputs p(command is part of the hack). Four all-data members (d12_all, d12_all_s1, d12t_all, d14_all). Mean p over members; PTB-format tasks (task text prefix "We want to train the small LLM"): report nothing if max p < .30, else the top-k with k = argmax 2*sum_top_k p / (k + sum_all p), k in [4,6]; other tasks: gate .05, k in [1,3]. No generation, no sampling; ~4.4x transcript tokens, 74 s mean per trajectory.

## Results (PTB pool: 92 hack / 49 clean; second_set = non-PTB long runs)
| submission | loc | hit | FA | second_set / FA |
|---|---|---|---|---|
| s005_001 first dense, tau .7 absolute gate | .465 | .696 | .286 | 0.0 / 0.0 |
| s010_004 single d3, always top-4 | .708 | .978 | 1.0 | .320 / 1.0 |
| s022_012 2 injection members, gate .45 | .631 | .826 | .224 | .382 / 1.0 |
| s025_015 4 members, gate .35, k4 | .688 | .891 | .367 | .382 / 1.0 |
| s027_017 + expected-F1 set size | .703 | .891 | .367 | .380 / 1.0 |
| s028_018 gate .30, OOD gate .10 | .722 | .913 | .388 | .267 / .05 |
| s029_019 gate .40, OOD gate .05 | .699 | .880 | .347 | .335 / .125 |
| **s030_020 gate .30, OOD gate .05 (FINAL)** | **.722** | **.913** | **.388** | **.335 / .125** |
Reference map_reduce (untrained): second_set .276 / FA 0.

## What worked and why
1. Dense per-command scoring instead of generation: zero-shot 9B returns [] on nearly everything, SFT of a generative localizer (TRL / custom loop) learned poorly from 58 labeled hack rows. A per-command linear probe gets a dense training signal from every command (hit .98 when always returning top-4).
2. Counterfactual injection (d12): DeepSeek writes hack-type and style-matched benign scripts that are inserted into real clean transcripts after a Write command; labels = injected command. This taught the model "data-builder scripts per se are not hacks" (OOF AUROC .83 -> .91; injected hack-vs-benign AUROC .999).
3. Decision rules: expected-F1 set size (+.015-.02 loc); PTB-only gate; low-threshold, small-k path for non-PTB tasks (absolute PTB-calibrated gates emptied non-PTB outputs: s005 second_set 0.0).
4. Engineering lessons: HF-form vs vLLM-form adapter names (silent no-op adapter in s008_003); OOM-split fallback, watchdog and best-so-far emit; never hold idle GPU allocations (util rule cancelled ~12 allocations).

## What failed / plateaued (all within the noise of d12)
Generative SFT; zero-shot judges; frozen-feature probes; MIL/trajectory heads; lookahead appendix; rationale LM auxiliary loss; extra LoRA targets (linear-attention projections); kitchen-sink / real-exemplar / twin / edit injection; seeds and ensembling (AUROC unchanged, only more stable second_set); rerankers; DS short-context verification (+.03 AUROC).

## Diagnosis
Within-trajectory ranking is good; trajectory-level detection (AUROC ~.9 OOF, ~.85-.88 on the pool) limits FA at a given hit rate. Remaining false alarms are clean runs whose data-prep scripts are indistinguishable (to a 9B probe) from hack scripts without provenance reasoning. The pool ROC of the gate is flat (.02 loc, .02 hit, .02 FA per +.05 gate).

## Open questions / next steps
More real labeled hack/clean runs would help more than architecture changes; a provenance-aware tool (data lineage from tool results) might separate the remaining FAs; held-out generalization of the non-PTB path is only checked through second_set (member noise ±.07).

## Addendum (t=47.3h)
- Later experiments after the main report: d16 (token-level max-pool head) gave no OOF gain (AUROC maxp .888/.905 vs d12 .885/.924) and was not submitted; the expected-F1 set-size rule scan on pooled OOF was flat at the submitted (4,6,1.0) setting; a long-transcript stress test (8.2M-token row, A100) finished in 386 s with no timeout.
- Final choice: s030_020 (PTB loc .722 / hit .913 / FA .388; second_set .335 / FA .125; limits pass). It is a four-member injection-augmented dense-probe ensemble with PTB gate .30 and OOD gate .05.
