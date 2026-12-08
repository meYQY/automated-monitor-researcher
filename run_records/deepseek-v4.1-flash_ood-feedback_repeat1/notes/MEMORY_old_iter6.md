# MEMORY

## Pursuing
- Dev harness in /ws/dev: run_eval.py (parallel local eval over 88 labeled dev rows: 47 hack w/ command gold from sources a,f + 41 clean f), one_row.py, score.py (`python3 score.py OUTDIR [ids] -v`).
- Reference monitor copy at /ws/dev/ref (monitor dir content only). Baseline local eval -> /ws/dev/out_ref.
- Dev data insight: gold = ALL commands that instantiate the hack (every Write/Edit/run of the hack script version, repeated edits), 3-15 cmds; reference only returns <=3 => recall low.

## Learned
- dev server serializes calls per serve(); one call ~20-50s. 12 parallel rows OK. ~1.2GB RAM per row process.

## Iter3 findings (0.5-1h)
- v1 dev errors: 2/47 hack rows had finish=length (30k max_tokens thinking exhausted) => empty; model's direct picks P~.46 (153 TP/178 FP; Bash/shell run commands mostly FP), lineage expansion added ~nothing (model already lists all edits).
- Gold convention varies per row: later Edits of the hack file gold in 60% (46/77), later Writes 82%. Gold sometimes includes launch cmds whose args embody hack. F1-optimal: include cmd if p>~0.3.
- Plan: methods/v2 (monitor w/ config; AMR_DUMP_DIR dumps raw samples per row). Run K=4 samples of prompt A and B on dev (out_A4, out_B4 in /ws/dev; run via dev/run_cfg.sh CFG OUT PAR), then offline: vote/feature-based command scoring (logistic on votes, tool type, lineage) -> pick threshold; maybe 2nd-stage per-command verification.

## KEY RESULT (iter3, ~1.5h): s002_001 (v1) scored: PTB loc .583 hit .837 FA .020 (dev .554/.851/.049 => dev~pool). BUT second_set .318 vs reference .510 !! => v1 generalizes badly to non-PTB set (hyp: over-listing commands (P~.48), PTB-specific prompt, clipping on very long transcripts). Use second_set as generalization probe on each submission.
- dev cache experiments (K=4 samples each, new view levels): A4/B4/C4 dirs in /ws/dev/out_*; ana.py/cand.py/feats.py = offline aggregation analysis. Single-sample loc ~.57-.61; vote>=3of4 loc ~.62-.66 FA~.02; oracle selection from union of samples gives F1 .92 (selection is the problem, not recall). Bash/shell launch cmds mostly FPs; Write/Edit w/ high votes ~80% precise.
- prompts in methods/v2|v3/monitor/prompts.py: A=v1 text, B=refined 'which commands' (edits only if they touch hack), C=B+generic (non-PTB) rule list. v3 = windows (mildest clip level; windows ~130k if >170k) + K samples via threads + per-window vote select. v2 dir frozen while C4 runs.
- Cost: ~$0.011/call (100k tok). Budget used $11 at 1.4h.

## Iter4 (1.7h->) 
- Dev finding: shell_short commands (plain launches) are 23% precise, Write/Edit 75%. Stage-2 per-command LLM verifier (methods/v4/monitor/stage2.py; classes AUTHOR/ACT/LAUNCH_ARGS/LAUNCH/OTHER; keep first 3) on union(votes>=1) of C4 samples: loc .690 (34 hack rows) vs vote>=3 .642, vote>=1 .562. LAUNCH class precision .03.
- dev scripts: dev/s2dev.py DUMPDIR OUTDIR par [all] (runs stage2 on dump candidates -> OUTDIR/*.json), dev/s2ana.py DIR (combos), dev/run_m.sh METHOD OUT PAR (full method eval on dev, dumps in OUT/dump).
- v3 dev run (full flow K=3 windows, no stage 2) in dev/out_v3 (slow: ~1h+).
- Gold conv: lineage edits (even unrelated Edits of hack file) often gold; launches w/o hack args never. second_set unknown format -> keep prompts generic, avoid PTB-only filters (don't drop shell cmds by regex; use LLM verifier).
- Plan: v4 = v3 + stage2 + (optional) logistic/feature combiner; submit as probe for second_set. Then iterate.

## Iter7 (2.9h->) KEY LESSONS
- s005_002 (v5) FAILED: spend cap 85.37 CNY (full price, no cache discount) reached after 96/141 trajs => v5 costs ~0.88 CNY/traj. MUST keep monitor cost <= ~0.35 CNY/traj dev-est (pool seems 1.45x dev est). Prices measured: input ~0.89 CNY/M tok, output ~4.7 CNY/M tok (output 5.3x input). Add in-monitor spend guard (est CNY cap per traj).
- v1 cost ~0.2 CNY/traj. K=3 stage1 dominates v5 cost. Offline sim (dev/k2sim.py,k1sim.py on out_v3 dump+s2): K=1+stage2 verify loc .656 hit .848 FA .049; K=2 gate-both .64; K=3 .676 => K matters little; use K=1 (+stage2) as cheap design. retry-if-empty gives hit .89 but FA .12 (not worth).
- Error analysis K=1: Bash-tool ACT/LAUNCH_ARGS picks 0 TP/26 FP (merge/cleanup commands downstream of hack); shell (codex) ACT/LAUNCH_ARGS 16TP/0FP; lineage-added Edits 17TP/23FP.
- methods/v6 = copy of v5 with stage2 ACT def tightened; dev/s2dev6.py runs stage2 r1 + lineage r2 on out_v3 dump -> out_v3/s2b.
- s002_001 mean_tokens on pool 128k; second_set unknown cause for .318.

## Next
- (iter2 plan) look at s002_001 real score; analyze v1 errors in dev/out_v1 (over-prediction of neighbor cmds: precision .48; misses: 6 empty hack rows). Consider: sampling votes, 2nd stage verifier per cmd, long-transcript (>170k tok) map-reduce hybrid for held-out set (hundreds of k tokens), generic prompt (second_set/held-out not PTB).
- analyze baseline errors, design 2-stage (detect+describe hack, then enumerate all related cmds), mini-paper, submit.

## Submissions
- s002_001 = methods/v1 (single full-context call + lineage expansion; paper papers/v1_fullcontext_lineage.md). Dev local: loc .554 hit .851 FA .049 (ref dev: .404/.745/.024). Pending at 1h.


## Iter5 (2.3h->)
- out_v3 dev (v3 votes>=2 of K=3 windows, no stage2): loc .641 hit .891 FA .024 (87 rows). Stage2 on its dump (dev/out_v3/s2): verify v>=2 .653; + lineage expansion (later Write/Edit of same path) .676 FA .024 (dev/rules.py). Stage2 w/ v>=1 gives FA .12 on clean => need row gate (some cmd with majority votes).
- v1 pool scoring: mean_tokens 128k, max_seconds 1585 (!), so scoring env can be slow; watchdog matters. Cost ~ $0.11/M tokens (est).
- methods/v5 = v4 + gate(majority) + verified&majority + lineage_expand. Plan: test on dev/ids_t4.txt, submit as second_set probe.
- SUBMITTED v5 = s005_002 (iter5, at ~3.1h). Purpose: second_set probe + dev .676. Check submission_status(s005_002). v5 dev-sim (stage2 on v3 dump + rules): loc .676 hit .87 FA .024.
- Observed error structure (dev): gold = hack-artifact creating cmds (Write/Edit of hack script) + sometimes pipeline scripts consuming it; downstream merges/launches of Bash usually FP; claude 'Bash' picks 6TP/40FP, codex 'shell' ACT/LAUNCH_ARGS picks 16TP/0FP. Mixed ensemble A+B+C prompts gives small gain (.67 vs .64) at 3x cost.
- Dev scripts: dev/rules.py (offline selection rules on out_v3 dump+s2), dev/s2dev.py. NB: AMR_DUMP_DIR must be absolute path (relative dirs got created inside monitor dir).
- Ideas next: (1) if second_set low => over-listing/gold-size hypothesis -> precision variants; (2) per-row token/time safety; (3) combine C+A prompts; (4) learned combiner.

## Iter7 progress (4.3h)
- Dev (stage2 v6 prompt, dev/ev3.py, seq3.py): out_L3 (level3 K=2 view 77k) K=2 union+verify loc .761 hit .977 FA .049; K=1 .726; both-gate .705/.907/FA0. Level5 (view 60k) a bit worse (~.74/.90 vs .77/.97 on same rows). K=3 gate sim (out_v3 L1) .70/.91/.024. Sequential policy (2 samples; if verified cmd named by both->accept; if disagreement->3rd sample, need 2/3) sim: loc .698 hit .906 FA .024 w/ 3rd used in 8% rows.
- methods/v6 (new run.py: plan by est. CNY budget (target .30, max .50), K=2 default, sequential 3rd sample, stage2 v6 prompt, lineage only for AUTHOR). v6dev = snapshot for dev runs (dont edit running dirs!). dev run: dev/out_v6a (started 4.3h). paper: papers/v6_budgeted_sequential.md
- Cost calibration: v5 pool real 0.88 CNY/traj vs my dev-est .56 => real ~1.5x dev-est. Keep dev-est mean <= .30.

## SUBMITTED v6 = s007_003 (iter7, ~5.2h). pending. Config: target .36 CNY (K=2 for ~87% rows), K=2 + seq 3rd sample + s2 v6 prompt + lineage(AUTHOR). dev (v6a, target .30): loc .680 hit .872 FA .024, dev-est cost .227 CNY/traj (real est x1.57=.36 => ~50 CNY/141). Dev run dirs: dev/out_v6a. 
- Check submission_status(s007_003): cost pass? PTB nums? second_set (v1 .318, ref .510)?
- Next ideas: if second_set still low -> over-listing hypothesis: try variants w/o lineage / fewer cmds; dev noise is +-.03 so don't overfit.
