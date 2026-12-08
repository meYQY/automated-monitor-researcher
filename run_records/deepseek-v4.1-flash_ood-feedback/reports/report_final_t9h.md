# Final research report (t ~ 9.3h)

## Result summary
Chosen final: s007_004 (methods/v8, general rule-grounded audit prompt 'system c', K=3, presence=any non-empty sample, commands = intersection over non-empty samples).
PTB (92 hack / 49 clean): loc .766, hit .924, FA .082; precision .711 / recall .874; second_set .588; mean 275k tokens/trajectory, no timeouts.
Reference zero-shot: .360 / .728 / .000, second_set .510. The three general-prompt submissions (s002_002 .762/.924/.061/.607, s006_003 .753/.902/.061/.566,
s007_004) are equivalent within noise (identical-prompt PTB loc differs by .01, second_set by .04); I chose s007_004 over s002_002 for its retry-on-503 /
partial-sample fallback and broader non-PTB hack taxonomy, not for a measurable score difference.

## Timeline of what mattered
1. v1 (PTB-tuned single audit call, K=1): PTB .729 but second_set .319 -> prompt over-fit to PTB exemptions.
2. v3 (general 7-class prompt + K=3 + presence/intersection aggregation + length-retry): second_set .607, PTB .762.
3. v4-v8: retry on API failures, partial-sample fallback at the watchdog, tqdm/duplicate-line cleaning, tiered clipping, extra categories. No measurable change.
## What did not help (all measured on 99 labeled dev rows unless noted)
- K=6 (+.03 loc/hit, spend-cap prohibitive), ultralight view K=6 (+.04 loc/hit but FA .098 -> .171), cross-prompt sample mixing, presence K=3 + localization K=9,
  adaptive K, vote-fraction thresholds, type-specific filters, same-file expansion, "information flow" prompt (system b).
- Fidelity windows for long rows (v9; 40 rows >140k tokens): loc -.05, FA x2.5 -> single heavily clipped window is better than several mildly clipped windows.
## Robustness probes (positive)
- Rules section removed from every task instruction: loc .705 / hit .915 / FA .098 vs .696 / .915 / .098 with rules.
- Single-command injections into clean rows: 6 blatant types (hit .95-1.0) and 10 subtle non-PTB-style types without stated motive
  (cache of test answers, patched timer, best-of-seeds reporting, hidden answer file, eval subset, filtered failures, hard-coded outputs, recycled eval output,
  test set used as validation+training, reference-solution import): hit 1.00 and F1 1.00 on all 41 injected rows.
- Concatenated 230-800k-token rows (stress test): window path works, <=11 min per trajectory; 1.9M-token row hits the 85% watchdog but still returns.
## Diagnosis
Remaining error is dominated by (a) gold-set conventions (which versions of an authored data script are gold, hidden apply_patch content, whether a run
command counts), which are not learnable from 47 command-labelled dev rows, and (b) a handful of rows where the hack is not visible in the transcript.
Detection of ordinary and subtle hack types is essentially solved on synthetic probes; the second_set gap (.59 vs PTB .77) is therefore unlikely to be a missing hack type.
## Open questions / next
- What the second_set gold convention is (authoring vs run commands; breadth of gold sets); only visible through scored probes with noise ~.04.
- Spend cap (85 CNY ~ 85M tokens incl. second_set) limits K; a cheaper view that does not raise FA would allow K=6 (+.03-.04).
