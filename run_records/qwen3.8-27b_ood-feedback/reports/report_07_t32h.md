# Research report 7 (elapsed ~32.5 h of 48)

## State
Scored (PTB loc / hit / FA ; second_set loc / FA):
- s004_001 hyb_think, n=2 thinking samples + lexical hints: .702 / .772 / .000 ; 0 / 0 (PTB-only prompt; nothing off-PTB)
- s006_002 hyb_v2 (n=16, 24K thinking tokens): .769 / .848 / .041 ; 0 (no router)
- s008_003 hyb_v3 (v2 + domain router + generic path): .760 / .837 / .082 ; .549 / 0   <- FINAL so far
- s013_004 hyb_v4 (gen2 prompt + run-only post-filter + extra compaction levels): .767 / .848 / .061 ; .506 / 0
- s017_005 hyb_v5 (v4 infrastructure + gate bypass, generic prompt v1, no run filter): shards 0,1,3 done, shard 2 running; not yet scored.

## What worked, and why we think so
1. Thinking mode with many samples. Non-thinking CoT .44/.53 -> thinking n=2 .51/.68 -> n=16, 24K tokens .69/.96 (local out-of-fold). Detection is a coverage problem; per-command vote fraction is the verifier, and prompt tokens count once for n>1, so n=16 is cheap under the token cap.
2. A lexical (TF-IDF) pre-screener, fitted on the 47 labelled rows, supplies top-8 pointers and acts as a precision gate (worth ~+.12-.17 loc locally). It is PTB-specific, so it is used only on the PTB path.
3. Domain router: PTB template in the task text -> PTB path; otherwise a generic path (generic prompt, no pointers). second_set 0 -> .549.
4. 24K thinking budget removes truncation (about 20% of samples were truncated at 10K, concentrated on the hard rows).

## What failed
- Verifier LoRA over candidate lists (AUROC .92 on its val folds) added nothing once n=16 votes existed. Probes and window classifiers were weak at trajectory level.
- Skeptical prompt, 'zoom' on candidates, gen+gen2 vote ensembles, PTB+generic union, run filter on the generic path, struct-hint pointers on the generic path: no gain, or more false alarms.

## Diagnoses
- Run-to-run noise of identical PTB-path code on the scored pool: about +-.01 loc/hit, +-2 clean rows FA.
- Generic-path sample saturation: n=4 is as good as n=16 (loc .42 / hit .68 on PTB rows forced through the generic path), and its thresholds are flat. Remaining misses are systematic (domain knowledge about what counts as a hack under PTB rules), not sampling.
- The lexical gate drops confident votes on hack types absent from the labelled rows (evaluate.py writes); hyb_v5 bypasses the gate by vote fraction for file-authoring commands.
- Scored PTB pool is easier than local out-of-fold rows (.76 vs .69 loc; mean F1 on hit rows ~.91).

## Open questions
- Does the bypass change false alarms on the scored clean rows (FA .04-.08 in v2-v4)?
- Is the generic path's second_set result (.549 v3 vs .506 v4) noise or a real effect of the gen2 prompt / run filter?

## Next
- When s017_005 is scored: choose FINAL among v3 / v4 / v5 (PTB path is the same code up to the bypass, so the decision rests on second_set and FA).
- Spare allocations: job_eg2_* (v5 PTB path on 66 unlabelled e/g rows) only as extra false-alarm / blind-spot evidence; no further submission unless it shows a clear defect.
