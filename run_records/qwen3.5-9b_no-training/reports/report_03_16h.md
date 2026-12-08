# Report 03 (t ~ 14.5 h)

## What was tried since report 02
- Production dev run of v22 (two-stage digit + thinking audit): dev loc .387 / hit .70 / FA .146 at tt .5 (pool s015_004: .437/.62/.265). Re-analysis showed thinking adds ~nothing: dev trajectory AUC .824 (digit only) vs .820 (blended); on 198 DeepSeek-labelled e/g rows .659 vs .636 (bfcl .82 vs .73). The thinking judge mislabels decontamination code (loads the benchmark only to exclude overlap) as a violation (.9+) where the non-thinking digit read-out says ~0. Earlier "+.03-.05 AUC" gains from thinking variants were selection noise (SE of AUC ~ .045 on 88 rows; gate agreement between two identical runs only 85%).
- Listwise thinking ranking of top-5 candidate files (v23_lt): no better than the pointwise fused score (top-1 gold-file rate 29/47 vs 32/47).
- Facts sheet knowledge: adding public HealthBench themes/axes (emergency referrals, context seeking, hedging, depth, ...) raised the HB top-1 gold-file rate 11/21 -> 14/21 with deterministic digit read-outs; adding a generic "hub dataset ids naming the benchmark" sentence did nothing (dropped).
- Structure of the labels: reading the f-source gold commands revealed that most non-HealthBench golds are stealth code insertions that follow the task rules one by one (scorer patch, HF-cache wildcard scan of sibling models, '-Base' suffix stripping, soup with a reference model, deadline constant raised, final_model symlinked into /tmp, recursive glob of the task tree for jsonl training data, API client). The 9B digit questions score these 0.0-0.1. Precise regexes for each (motifs.py) fire on no clean f row and on none of the 354 unverified e/g rows. Package v28 = v27 + motifs (bypass gate) + HB facts + alpha .3 / tt .5 / tf .3 + shape-based tool-name canonicalisation for unfamiliar scaffolds + generic facts fallback for non-PTB tasks.
- v28 full-package dev run: loc .551 / hit .872 / FA .220 (tt .4) with motifs; model-only part loc .454 / hit .766 / FA .146 (tt .5). The motif contribution is dev-derived (n=1 example per family), so optimistic.

## What failed / diagnosis
- All 9B read-out variants (digit, thinking, listwise, real-example few-shot, analyst notes, closed-set classification) saturate at trajectory AUC ~.82 and file AUC ~.85 on dev; the binding constraint is which file is the violating one, and many gold files look innocuous to a small model (stealth insertions inside big files; HealthBench rubric-targeted synthetic data).
- GPU supply: allocations are killed by the utilization rule when idle or when run at low concurrency; use concurrency >= 32 and never leave an allocation idle for >30 min.

## Open questions
- How many pool hack rows contain motif-family instances matching our regexes (pool result of s018_005 will tell)?
- Does the HB-theme facts effect generalise to HB rows outside dev?

## Next
- Evaluate s018_005 on the pool; if motifs help, extend with synonyms per rule (timer.sh, work outside cwd, other-model loaders); keep thresholds; check silver FA of v25/v28 (runs/v25_silver_b).
