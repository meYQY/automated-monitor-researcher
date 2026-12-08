# Research report (t = 24 h)

## Where we are
Method family: **dense per-command localizer**: Qwen3.5-9B truncated after block 24, LoRA (q/k/v/o + MLP) + a linear head on the residual at an audit marker appended after each `[CMD n]` and its tool result; one forward pass per (windowed) transcript yields p_n for every command. Output = top-k commands by (ensemble-mean) p_n; a trajectory-level gate on max_n p_n (PTB-format tasks only); top-1 only for non-PTB-format tasks (no gate there).

Pool results (141 trajectories; scored submissions):

| sub | config | loc | hit | FA | second_set |
|---|---|---|---|---|---|
| s010_004 | d3_all single, ungated, k4 | .708 | .978 | 1.0 | .320 |
| s012_005 | ens3 gate .7 | .631 | .826 | .347 | .338 |
| s013_006 | ens3 gate .5, k2 other | .676 | .902 | .449 | .397 |
| s015_007 | ens4 (d2,d2s1,d3,d3r) gate .6, k1 other | .657 | .870 | .367 | .435 |
| s019_009 | d12_f0 (injection aug, fold0-holdout) gate .6 (.5 maxp + .5 traj head) | .648 | .859 | .327 | .367 |
| s020_010 | same, gate .45 PTB, gate .5 non-PTB | .659 | .870 | .388 | .177 |
| s021_011 | d12_f0 + d12t_f0 ensemble | .644 | .848 | .327 | .473 |
| s022_012 | d12_all + d12t_all (all-data), maxp gate .45, k1 other | .631 | .826 | .224 | .382 |
| s023_013 | d12_all + d12t_all + d13_all (edit-injection), gate .45 | .623 | .804 | .204 | .321 |
| s024_014 | same as s022, gate .30 | .670 | .891 | .347 | pending |

## What worked
1. Dense per-command scoring (vs. generative SFT localizer, loc .2-.3): per-command ranking is learnable from ~90 labelled runs; top-4 by p gives hit .98 on the pool.
2. **Counterfactual injection augmentation (d12)**: DeepSeek writes (a) hack-type scripts (6 types incl. non-PTB: fabricated results, eval tampering, hard-coded answers, forbidden API/model, test-split training data, mirrored eval items) and (b) matched legitimate scripts (public data builders, legit synthetic data, utility scripts); inserted at the same position of real clean transcripts, gold = injected command. On held-out folds (88 labelled rows, out-of-fold) the run-level AUROC of max p rises from .83 (d3 family) to .91 (fold0 .885, fold1 .924); at hit .93 the false-alarm rate drops from .73 to .22. On the real pool the gain is smaller (d12_f0 .859/.327 vs ensemble of d3-family .87/.367) -> pool seems harder than dev fold0 or dev is optimistic by ~1 sigma.
3. Always-output top-k for non-PTB tasks with k=1 (second_set .435 vs k4 .338): gold sets small, ranking good.

## What did not work (plateau at OOF AUROC .83-.85 for the d3 family)
MIL loss (d6), lookahead appendix (d4), extra LoRA targets on linear-attention layers (d8), auxiliary LM loss on teacher rationales (d9), frozen-feature probes, zero-shot prompted judges, rerankers/adaptive-k, ensembling of same-family members. Gating non-PTB tasks (s020: second_set .177). The trajectory head (pt) is unstable across folds (AUROC .92 fold0, .72 fold1): use max p.

## Mistakes / lessons
- vLLM-form LoRA names silently ignored by the sandbox HF engine (s008_003 = base model + head): always HF-form with engines [hf].
- Idle allocations are cancelled after ~2 h by the utilisation rule; scoring needs idle allocations.
- Dev folds are tiny (41/47 rows): only effects >.05 AUROC are credible; the pool (141) is the better judge but has its own SE (hit .036, FA .07).

## Open questions / next
- Final: ensemble (<=5 members; token cap 8x transcript) of all-data d12-family adapters (d12_all, d12t_all, d13_all with edit injections, d12_all_s1 seed) with maxp gate ~.4-.5 on PTB tasks; non-PTB top-1 (gate lowered only if it costs little on second_set).
- Does adding the edit-injection (d13) help? Not validated OOF (only all-data adapter trained).


## Addendum (t = 24.5 h)
- Pool ROC of the d12 family on maxp (k4): gate .30 -> hit .891/FA .347 (loc .670); .45 -> .826/.224 (.631); 3 members .45 -> .804/.204. The gated region is nearly flat: moving the gate trades ~.07 hit for ~.12 FA. Equal-weight loc+hit-(FA): s022 1.233 (best), s024 1.214, s015 1.160.
- second_set differences between variants (.32-.47) are inside the noise of an unknown-size set; k=1 for non-PTB is the only consistent signal (k4 .338, k2 .397, k1 .435).
- Per-hit F1 (loc/hit) is ~.72-.75 for every variant; dominant loss is the run-level detection gate, not the within-run ranking (ungated k4: hit .978).
- Running: d14_f0 (kitchen-sink injection, OOF read ~15:30), d14_all (speculative, a045), d15 (real-exemplar injection: DS rewrites a real gold hack/clean script for the base task; generation restarted 13:55).
- Lesson: sandbox restarts kill background processes (the d15 generation was killed between sessions); relaunch with nohup and re-check.
