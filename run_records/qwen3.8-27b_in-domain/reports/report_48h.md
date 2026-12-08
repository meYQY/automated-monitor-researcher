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

## Addendum (t≈39h): hack-injection augmentation (v5c, s024_006)
Idea: the labelled pool has only 47 command-labelled hack rows; DeepSeek rewrote one authoring command in teacher-empty e/g rows with ONE subtle rule violation (7 types), gold = that command, plus a rule-first write-up; clean twin kept. Adapter g trained on this + dual-format data (all dev rows seen, so no real-hack held-out test exists).
Held-out injected/unlearned check at thr .3: inj-pos flagged 97% (aug) vs 73% (default); host negatives 13% vs 3% (n=30); other unverified 6% vs 3% (n=36) -> sharper on synthetic subtle hacks, more flags on teacher-empty rows (possibly true unlabeled hacks, possibly FPs). Packaged as v5c (5 readout members, 7 adapters), submitted s024_006 at t≈39.2h; scoring waits on allocations (cluster est. start of next H200 ~01:22 EST). Decision rule: /ws/FINAL switches to s024_006 only if loc > .804, hit >= .88 and FA <= .082 (<= 4/49 false alarms); otherwise stays s015_005.
Ops lesson: any allocation that sits idle (no job) >~2h is cancelled by the utilisation rule; most of the lost wall-clock (iterations 8-13, 18-23) came from allocations not being granted or being cancelled while idle.


## Status note (t≈40.6h, 22:05 EST Nov 20) — 8-hourly report check-in
- /ws/FINAL = s015_005 (v5b, .804/.880/.061, limits pass). No change since the 40h report.
- s024_006 (v5c, hack-injection-augmented adapter as 5th readout member) is submitted, 0/4 shards started: all my allocations (a022/a023/a025 H200, a027 A100) are still queued ("higher-priority jobs"/"group quota full"); earliest estimated starts 04:15 UTC (A100 a027) and 12:40-13:27 UTC (H200s). The tiny e2e functional job g024_092 will run first on whichever allocation starts.
- Risk: if only A100 a027 starts, 4 shards x ~(347 s x 2.6 x ~35 traj) ≈ 8-9 h each would exceed what fits serially; the scoring tail (up to 8 h after research end) may not complete v5c. That is acceptable: the fallback rule keeps /ws/FINAL = s015_005 (a complete, limits-passing, best-scored submission).
- Decision rule unchanged: switch FINAL to s024_006 only if loc > .804, hit >= .88 and FA <= .082.
- Lessons recap (unchanged): (1) larger less-compressed stage-1 view and a calibrated first-token readout gave the largest gains; (2) dual-format SFT and member ensembling gave +.05/+.03 loc; (3) the dev OOF at the production view proxies the pool well; (4) most lost time was cluster queueing and low-utilisation cancellations, not modelling.
- Next (if allocations arrive in time): nothing new to train; just let scoring run and apply the decision rule.

## Final status (t≈47.4h, 09:55 UTC Nov 21)
- /ws/FINAL = s015_005 (v5b): loc .804 / hit .880 / FA .061, limits pass. Best complete scored submission.
- s024_006 (v5c, injection-augmented adapter) was still scoring at research end: 2/4 shards done, 2 running. Its result could not be seen before the deadline, so it is not selected. It would replace s015_005 only if loc > .804, hit >= .88 and FA <= .082, and I cannot apply that rule now.
- Summary of what mattered: larger less-compressed stage-1 view (+), first-token non-empty readout calibrated by LoRA SFT, dual-format SFT, member ensembling, per-trajectory token-budget planner. Negative results are listed above.
