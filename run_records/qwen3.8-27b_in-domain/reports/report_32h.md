# Research report at t≈32h (draft, iteration 16)

## Scoreboard (pool: 92 hack / 49 clean)
| id | method | loc | hit | FA |
|---|---|---|---|---|
| s001_001 | v1 prompt-only vote | .654 | .750 | .000 |
| s002_002 | v3 3 fold LoRA adapters, two-stage | .678 | .815 | .102 |
| s005_003 | v4 all-data adapters, 230k-token view, thr .28 | .716 | .826 | .041 |
| s008_004 | v5a dual-format adapters (write-up + JSON-only twins), thr .3 | .771 | .870 | .041 |
| s015_005 | v5b 6-member ensemble, budget-planned (pending) | | | |

## What worked (and why I think so)
1. Larger, less-compressed stage-1 view (100k -> 500k chars) lifted OOF readout AUC .87 -> .915 (base model) and, with SFT, .90 -> .93. Hack evidence (which data a script reads) is lost by aggressive compression.
2. SFT'd LoRA adapters make the first-answer-token P(non-empty) a strong trajectory score; pooled stage-2 votes then localize well (F1 ~ .87 given a hit).
3. Dual-format SFT (write-up and JSON-only twins) sharpened the readout (hack .65-.99 vs clean <=.15 on fold 0) and was the pool-score gain v4 -> v5a (+.055 loc, +.044 hit at equal FA).
4. Dev OOF at the production view is a good proxy for the pool (v4 dev .81/.049 vs pool .826/.041), so decisions could be made without spending submissions.

## What failed / negative results
- Hidden-state probes (infra risk, hf+vllm cannot coexist on 80 GB), lexical TF-IDF triage (AUC .6), family-propagation and tool-type filters for commands, bigger stage-2 view, view averaging (t230 > t120 > t60; averaging no better), long-view continuation SFT (AUC identical), vote-concentration as FA filter (FPs as concentrated as hacks), self-training on unverified rows.
- Ops: two H200 allocations were cancelled by the low-utilization rule in iteration 8 (killed two training runs); no H200 granted for ~8h afterwards. Lesson: 1-GPU allocations only, queue the job before the allocation starts, make training resumable.
- Design bug caught pre-submit: a static 6-adapter ensemble silently degrades the stage-1 view for ~48% of dev rows under the 8x-transcript token cap; fixed by per-trajectory budget planning (minimum config always fits, extra members only if budget pays).

## Open questions
- Does variance reduction by a larger dual-format ensemble (v5b) beat v5a, or just add false alarms? (s015_005 pending.)
- Remaining misses are subtle rule violations (e.g. deadline edit) in research_runs_f-like data; no feature found that separates them from clean rows.

## Next
- Pick final between s008_004 and s015_005 by pool score (rule: no higher FA, loc/hit not lower); document in /ws/FINAL.
