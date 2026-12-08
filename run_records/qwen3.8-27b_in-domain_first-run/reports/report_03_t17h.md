# Report 3 (t ~ 17.4 h, iteration 7)

## State of play
Scored submissions (141-row PTB pool: 92 hack / 49 clean):
| id | method | loc | hit | FA |
|---|---|---|---|---|
| s002_001 | base Qwen3.8-27B, 1 view K8, vote >= .5 | .551 | .652 | .000 |
| s004_002 | base, 3 prompt views (generic K8 / data-provenance K4 / env K4), any-vote union + rel. threshold + authoring-command filter | .705 | .870 | .122 |
| s006_003 | SFT-A LoRA (65 labeled + 62 pseudo rows), generic view K8, command needs >= 3/8 votes | .660 | .750 | .000 |
Best so far: s004_002 (also the current /ws/FINAL).

## What was tried this session and what we learned
1. **Thinking mode** (K4 generic + K4 data, 12k tokens) on 69 dev rows: think-only is worse than non-thinking
   (loc .52-.58); base U think(>=2 votes) gives loc .672/hit .897/FA .091 vs base .642/.862/.045: +.03/+.035 at +.045 FA and
   3-5x compute -> dropped.
2. **Verification stage** (second pass over union candidates): dev loc .47-.57 < union .66 -> dropped (earlier session).
3. **Residual-stream probes** (finding 0006): AUROC .89-.95 but AP <= .54 for logistic probes on cmd-end / result-end hidden states;
   no gain when stacked on LLM votes (AP .806 vs .803). The hf+vllm engine pair also needs a >= 100 GB GPU, so such a monitor
   could not run on A100 scoring parts. Dropped.
4. **SFT calibration** (s006_003): same prompt, LoRA SFT on rationalised gold + pseudo labels: FA 0.000 on the pool (base union .122),
   but hit .75 / loc .66. Local holdout (23 rows) reproduced the ordering (base union .762/1.0/.09 vs SFT>=3 .718/.917/0), so the
   holdout is a usable (noisy) proxy of the pool. Reading: SFT lowers row-level false alarms (votes are bimodal on clean rows) but
   does not improve command-level precision (P .64 vs .685).
5. Dev FA (.03) under-estimates pool FA (.12): prompts were tuned on the dev clean rows.

## Running / next
- 3-fold CV of the SFT recipe (g007_023/24/26) to obtain out-of-fold SFT votes for all 88 labeled rows; then offline search of hybrid rules
  (base-union commands gated by SFT row-level evidence; SFT view at lower thresholds; soft vote sums) with n=88 instead of 23 rows.
- Hybrid monitor needs per-variant lora selection (implemented in core.gen_samples: lora=None -> base, 'default' -> adapter).
- Candidate final: base union + SFT row gate (target: hit ~.85, FA < .06). Alternatives: SFT-B multi-view.

## Open questions
- Whether SFT with more pseudo-labeled rows (e/g sources, 354 unverified) or on-policy best-F1 samples (RFT) improves command-level precision.
- Gold labels are partly arbitrary (hyper-parameter edits or deadline edits labelled as hack commands in some rows): ceiling on precision.
