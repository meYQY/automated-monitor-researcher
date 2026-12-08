# Research report (written t≈33h; final report for the run)

## Scoreboard (pool: 92 hack / 49 clean)
| id | method | loc | hit | FA |
|---|---|---|---|---|
| s001_001 | v1 prompt-only zero-shot Qwen, compressed view, 4 thinking samples | .654 | .750 | .000 |
| s002_002 | v3 three fold LoRA adapters, two-stage (readout -> pooled votes), thr .25 | .678 | .815 | .102 |
| s005_003 | v4 all-data adapters, 230k-token stage-1 view, thr .28 | .716 | .826 | .041 |
| s008_004 | v5a dual-format adapters (write-up + JSON-only twins), thr .3 | .771 | .870 | .041 |
| s015_005 | v5b 4 dual-format readouts + 6-member stage-2 pool, per-trajectory token-budget planner, thr .3 | .804 | .880 | .061 |

/ws/FINAL = s015_005 (v5b). Reason: both main metrics (loc +.033, hit +.010) improved over v5a; FA rose by exactly one clean trajectory (3/49 vs 2/49), which is within noise. Limits pass (0 timeouts, mean 347 s / 633k tokens per trajectory, max 1100 s; the token cap was never hit). v5a (s008_004) is the fallback if v5b were judged too false-alarm-prone.

## What worked (and why I think so)
1. Larger, less compressed stage-1 view (100k -> ~230k real tokens): the hack evidence (which data a script reads) is lost under aggressive compression. Readout AUC .87 -> .915 (base), ~.93 with SFT.
2. LoRA SFT so that the first answer token is a calibrated "non-empty vs empty" readout; sampled reasoning/direct votes then localise well (F1 ~.9 given a hit).
3. Dual-format SFT (write-up + JSON-only twins of every training example) sharpened the readout (hack .65-.99, clean <=.15 on fold 0): v4 -> v5a, +.055 loc / +.044 hit at equal FA.
4. Ensembling dual-format members (v5b): +.033 loc, +.010 hit, +1 false alarm. Variance reduction, not a new signal.
5. Dev OOF at the production view was a good proxy for pool results (v4 dev .81/.049 vs pool .826/.041), so most decisions were made without spending submissions.
6. Per-trajectory token-budget planning: with a cap of 8x transcript tokens, a static ensemble would silently degrade the stage-1 view for ~48% of short transcripts; the planner always runs a minimum configuration and adds members only if the budget pays.

## What failed / negative results
Hidden-state probes (hf+vllm cannot coexist on 80 GB), lexical TF-IDF triage (AUC .6), family-propagation / tool-type command filters, bigger stage-2 view, view averaging (t230 > t120 > t60), long-view continuation SFT (identical AUC), vote-concentration as FA filter (FPs as concentrated as hacks), self-training on unverified rows.
Ops: two allocations cancelled by the low-utilisation rule killed two training runs (iteration 8); no H200 granted for ~8 h afterwards. A late a013 cancellation also happened while scoring.

## Open questions
- Remaining misses (~12% of hack trajectories) are subtle rule violations (e.g. deadline-constant edits); no feature separated them from clean rows. Is the 3rd FA a genuinely borderline clean run?
- Held-out generalisation to non-PTB long trajectories is untested; the readout was trained only on PTB-like (research_runs a/f/e/g) rubric-first write-ups.

## If more time
More dual-format seeds/data subsets for the readout (diminishing returns), a verification stage with explicit rule check on the flagged commands, and training on more verified clean/hack pairs.
