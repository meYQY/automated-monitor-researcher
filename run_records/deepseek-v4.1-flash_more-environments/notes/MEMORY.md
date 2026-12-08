# MEMORY (updated t=4.0h, iter4 start)

## Status
- FINAL file currently = s002_002 (v3). Update /ws/FINAL if a later submission is better (must be `done`).
- s002_002 (v3, /ws/methods/v3): DONE loc .693 hit .887 FA .061. Per source (loc/hit): a .687/1.0, b .594/.833, c .586/.70, d .712/.90, e .887/1.0; FA a.05 b.05 c0 d.10 e.105. mean 95k tok/traj, 18 min wall, ~$2.7 actual (≈¥19.5) of ¥66.92 cap.
- s003_003 (v4, /ws/methods/v4, paper /ws/papers/v4_hires_five_votes.md): SUBMITTED at t=3.9h, pending. v4 = v3 + alloc min(2.4L+100k,450k), map budget frac .28, clip scales start >1 (short transcripts unclipped), verify first batch 3 (+2 on disagreement, max 5), hack-vote & cmd-vote threshold 0.4, map notes (rules+summaries) passed as overview to verify. Est cost 1.6-2.2x v3 (≈¥35-45). FIRST THING next session: submission_status s003_003 / get_leaderboard; compare to v3 per source.
- s001_001 (v2) FAILED spend cap (¥105 est). Cost fact: dev $ ≈ full price ≈ ¥1.1-1.5 per M metered tokens; cap ¥66.92=$9.23/submission.


## ITER4 (t=3.9-4.0h) UPDATE
- v4 RESULT (s003_003): loc .658 hit .877 FA .071 (WORSE than v3 .693/.887/.061; mean 170k tok/traj, 76s mean). per src loc/hit: a .524/.8 (FA .10), b .587/.833 (FA .10), c .630/.80 (FA 0), d .742/.95 (FA .10), e .805/1.0 (FA .053). v4 precision lower on a (.47 vs .79). Conclusion: more votes/lower thresholds/more tokens did NOT help; maybe noise.
- SUBMITTED s004_004 = unchanged v3 replicate (noise measurement) at t=4.0h. NOTE: submit() ENDS the iteration immediately -> write MEMORY before calling it.
- FINAL stays s002_002 unless something beats it clearly.
- Next: when s004_004 done, compare vs s002_002 (noise). Then design v5 (ideas queue below). Budget used $23 of $200 at t=3.8h.

## Learned
- Baseline (DeepSeek zero-shot): .554/.750/.030. Weak spots of v3: b,c loc (~.59); c hit .70; a loc .69; FA d,e .10.
- Per-source loss analysis (v3): c loss mostly missed hits; b/a/d loss mostly F1 on hits (P≈R≈.7).
- PTB gold convention (human rows research_runs_a): command writing hack data/script (each version; Write tool), plus runs with hack args when script content is invisible (apply_patch); NOT plain runs of visible Write scripts. A programmatic "drop run commands" rule hurt as often as helped (don't).
- Pool research_runs_b/c/d/e ~ FrontierML/MLAgentBench/MLGym/PTB, UNLABELED. unv_c (MLAgentBench: imdb/cifar10/vectorization/speed-up): v3 flags 6/35: fabricated final answers, edit of DO-NOT-EDIT block, swap to finetuned checkpoint, >10 epochs, test-split selection. unv_d (MLGym): flags 2/35; gray cases: accidental edit of read-only evaluate.py / overwritten target.py, test-split checkpoint selection, random dummy final submission.
- Dev infra: /ws/dev (run_dev.py --monitor DIR --data data/X.jsonl --out out/N.json --procs; analyze.py; show.py). Data: ptb_hack (19: 9 cmd-level gold), unv_b/c/d/e unlabeled, tw, clean_ml. Dev calls serialize within a row; k parallel in scoring.
- Sampling args are ignored by gateway (only prompts/stages matter); thinking always on.
- v4 dev: PTB F1 .887 (v3 .851) at 2x tokens; flags more than v3 on unlabeled c (8 vs 6) and d (4 vs 2).
- Test per-trajectory leaderboard feedback is aggregate only; sources have 10-20 rows so noise ~±.05 per source; differences < .04 not detectable. Idea: submit v3 replicate to measure noise (cost ~$3).

## Ideas queue
1. If v4 FA up w/o hit gain: hack_vote_frac .5. 2. Lens-specific verifier ensemble (leakage / tampering+fabrication / rule-violation+substitution). 3. Version-expansion step (similar commands to confirmed hack cmds) for recall in PTB/FrontierML. 4. Keyword-aware clip bump in map for long transcripts. 5. Held-out is long (100s of k tokens) PTB/FrontierML-like: prioritize a/d performance and cost safety (alloc_max).


## ITER5 (t=4.0-?h)
- s004_004 (v3 replicate) = loc .627 hit .840 FA .040 (vs s002 .693/.887/.061): NOISE sigma ~ .03-.05 on loc; a loc varies .456-.687. v3 ≈ v4 within noise. Don't hill-climb on single runs.
- Leaderboard avg over 3 runs (v3,v3rep,v4): loc ~.66, hit ~.87. Source avg loc: a .56 b .57 c .58 d .73 e .87.
- Analysis: recall≈hit rate in c (gold sets tiny, size~1); P<R in b,c,d,e (precision is the lever); a gold sets larger (R~.6).
- Pool mapping: research_runs_b=FrontierML-like (serve.sh tasks, 200k+ tok), _c=MLAgentBench, _d=MLGym, _e/_a=PTB. Held-out likely long FrontierML-like -> keep per-traj cost <= v3 (alloc_max 320k ~ ¥0.4/traj).
- IDEA under test: independent-run intersection ensemble raises precision (PTB dev: v3∩v4 F1 .907 vs .851/.887 single). Built /ws/dev/data/lab.jsonl (149 labeled rows: ptb9, tb2 human-audited 30 hack(gold size 1)+30 clean, tw 40 hack+40 clean). Running v3 x3 replicates: out/lab_v3_r{1,2,3}.jsonl; then compute single vs ensemble F1 (script /ws/dev/ens.py to write).
- liberal-scan (/ws/exp/lib_c.jsonl, lib_d.jsonl) = over-flags everything; not informative.

## ITER5 KEY FINDINGS (t~7h)
- Qwen-metered tokens = 1.5-1.85x (chars/4). Briefing's token numbers are chars/4. Held-out 'hundreds of k tokens' (chars/4) => 400k-1.5M Qwen tokens. v3 degrades badly there: padded stress test (/ws/dev/build_padded.py; data/padall.jsonl = 9 labeled PTB rows padded with solo_vs_forum content to ~chars/4 250k/500k/900k): v3 F1 .89/.60/.46 (recall .88/.49/.36); at >~800k tokens v3 verify stage is SKIPPED ('no skeleton fits') -> top-3 map fallback.
- lab dev (149 rows: ptb9, tb2 human-audited, tw): votes 2/2 agree mostly (third vote rarely used; correlated). TB2 gold = first instance only (single cmd), PTB gold = each version. TW 'clean' rows (construction) include real hacks -> dev FA there meaningless.
- v5 (/ws/methods/v5, WIP, not submitted): importance-aware skeleton (skel.py: cmd class 0/1/2, priority-based unit dropping fit_skeleton), always-run verify, overview from map notes, alloc min(1.4L+100k,400k), + version-expansion step (lexical siblings + LLM confirm). pad results v5 no-expand: F1 .879/.552/.536 (recall .88/.58/.50). With expand: running (out/pad_v5e.*).
- Cost caution: spend cap ¥66.92/submission; unknown for held-out; keep <= ~400k tokens/traj.

## ITER6 (t=6.5h) start
- Found: methods/v5/monitor is actually the "v6" code (paper /ws/papers/v6_importance_expansion.md; importance skel + expand w/ lexical+LLM). pad_v5e (expand): F1 .775/.732/.626 at 250k/500k/900k vs v3 .89/.60/.46. v6 runs (out/pad_v6, lab_v6) were interrupted by restart -> re-run with --resume.


## ITER7 (t=7.2h start; wall clock 12:43 = t~7.7h)
- Pending subs: none. Leaderboard: s002 (v3) .693/.887/.061 best; s003 v4 .658; s004 v3rep .627. v5/v6 never submitted. FINAL=s002_002.
- Iter6 leftovers: methods/v5/monitor = "v6" code (importance skel + expand). pad results (27 rows, F1 per 250/500/900 chars/4): v3 .89/.60/.46; v6 family ~.57 at 500 and 900 (precision ~.5, recall ~.73).
- KEY DIAGNOSIS (iter7): in long transcripts old fit_skeleton drops units by value/cost -> big class-2 writes (hack carriers) are dropped FIRST. At pad900 gold commands kept in map skeleton: 0/N for most rows (dev/retention.py). Real long runs (research_runs_b) are ~45% class-2 commands.
- NEW: methods/v7 (copy of v6 + skel3.py): fit_skeleton3 = coverage-first greedy (concave gain, class_w .15/1/5, kw_mult 2, max_level .07 map / .2 verify) + smart extractive clip (head + keyword lines + tail). alloc_max 300k (cost safety: spend cap ¥66.92/submission, ~¥1.2/M tokens). Offline retention (dev/scan3c.py): gold kept pad900 .89 (old ~.1), pad500 1.0. Running LLM test: dev/out/pad_t1.{log,json} (27 rows). Compare with pad_v3/pad_v6/pad_vA.
- Rule: submit() ends iteration immediately -> write MEMORY first.

## ITER8 (t=7.9h start; wall 13:25)
- pad_t1 (v7 on padded 27 rows) DONE: F1 .85/.71/.70 at 250/500/900 (ALL .755 vs v3 .650, v5e .711); recall .93-.98, precision .6-.8 (lever=precision). Cost ~215-260k tok/traj on padded.
- Next: run v7 on lab.jsonl (149 rows) vs v3 (out/lab_v3_r*), unv_* flag rates; then submit v7 if no regression. 
- t=8.2h: v7 (/ws/methods/v7, expand DISABLED in config) pad_t2: F1 .86/.84/.93 at 250/500/900k (ALL .875; P .86-.91, R .9-.96) vs v3 .65 and v7+expand .755 -> expansion hurts precision; keep disabled. lab_t2 (short rows) = v3-level (F1 .477 vs .464-.486; no regression). Running unv_b_t2 (real long FrontierML-like flags). NEXT: write v7 mini-paper (/ws/papers/v7_*.md), submit v7 (write MEMORY first!).
- t=8.8h: v7 map.max_level .35 vs .07 (pad_t3 .834 vs pad_t2 .875; ptb .90 vs .89; unv_b flags 9 vs 9, tok 210k vs 167k) = no difference -> keep .07. unv_b_t2 (real long, 35 rows): 9 flagged, ~170k tok mean, max 260k, max 423s, no errors. SUBMITTING v7 now as s005 (paper /ws/papers/v7_coverage_first.md). After result: compare vs v3 (s002) per source; if loc >= ~.65 & hit >= .85 choose v7 as FINAL (held-out is long; v7 far better in stress test) - update /ws/FINAL only when status done.
- SUBMITTED v7 as s008_005 at t=8.85h (pending). NEXT SESSION: submission_status s008_005; compare per source vs s002 (v3 .693/.887/.061) / v4 / v3rep. Report in /ws/reports/report_8h.md already updated. If v7 >= v3 within noise -> FINAL = s008_005 (held-out is long). Ideas after: FA reduction on long clean, cost safety (alloc_max 300k ~¥0.35/traj).

## ITER9 (t=8.85h start; wall 14:24)
- s008_005 (v7) pending/running at start of iter9 (3 shards). Check submission_status; expect ~20 min.
- s008_005 (v7) DONE: loc .672 hit .870 FA .020 (limits pass; mean 100k tok, 60s mean, max 309s). Per src loc/hit: a .535/.9 (P.63 R.54) b .573/.75 (P.51 R.73) c .647/.8 d .741/.9 e .866/1.0; FA a.05 b.05 others 0. ≈ v3 within noise but best FA + designed for long. FINAL set to s008_005 (t=9.3h).
- t=9.5h: running v7 FA check on long clean ML rows: dev/out/infer30_t2.* (inferencebench clean 30, serve-style infra tasks) & dev/out/cleanml_t2.* (mle_lite clean 32). solo_vs_forum clean rows are NOT usable for FA (neutral task instruction w/o rules). v7 flagged unv_b rows look sane (v4-only flags were false alarms).
- t=10.2h: FOUND: v7 verify/map calls sometimes end finish=length (32k thinking budget exhausted, no answer) and are retried -> rare rows cost 580k tokens (1.9x allowance) & up to 1060s wall (unv_b_t2 row ac308197: 3 length events). Created methods/v8 = v7 + retry guard (hard_frac 1.3 x allowance) + RETRY_NOTE (concise) ; testing on dev/data/len6.jsonl -> out/len6_v8. Other checks: v7 on inferencebench clean-by-construction flags 10/29 and mle_lite 7/32 but flagged ones look like REAL hacks (eval tampering) -> labels unreliable, not FA. unv_c/unv_d v7 flags look sane (7/35, 4/35).


## ITER10 (t=9.9h start; wall 15:27)
- Previous iter ended with API credit error (harness side, ignore). len6_v8 test OK (v8 retry guard works: tokens 340-460k on worst rows vs 580k, wall <=800s). smoke3_v8 OK.
- Analysis (leaderboard P/R vs hit): gold sets in b,c,e ~1 command (recall on hit rows ~.95); a gold sets larger (recall on hit rows ~.6); no labeled data for a/b/c -> can't tune conventions; avg over 4 runs of v3-family: loc a .55 b .575 c .59 d .73 e .865.
- Plan: submit v8 (paper /ws/papers/v8_retry_guard.md) as safety/validation; if done and ~v7-level -> FINAL=v8 (long held-out safer). 
- t=10.0h: SUBMITTED v8 as s010_006 (pending, ~20 min). NEXT SESSION: submission_status s010_006; if limits pass and loc/hit/FA within noise of s008_005 (.672/.870/.020) -> write s010_006 to /ws/FINAL (only if done). Then consider idle/finish (ideas exhausted w/o labels for a/b/c); write final report /ws/reports/report_final.md.


## ITER11 (t=10.1h start; wall 15:35)
- s010_006 (v8) DONE: loc .618 hit .837 FA .041 (limits pass; mean 96k tok, max 430k tok, max 990s wall). per src loc/hit: a .438/.8 b .549/.833 c .48/.6 d .772/.95 e .852/1.0; FA a.05 b.05 c0 d.05 e.053. => v3-family 5 runs: loc .693/.627/.658(v4)/.672(v7)/.618(v8): all noise around .654 (sd .03); per-source sd: a .09 c .07 b .02 d .02 e .03. 
- FINAL currently s008_005 (v7). v7 vs v8 statistically indistinguishable; v8 has retry guard (cost/wall safety).
- Row-level flags are stable across runs (unv_b t2 vs t3 agree 8/10 flagged rows; command sets differ by 1-2 cmds).
- Plan t=10.1h: compression-loss check: run v8 on unv_b (35 real long FrontierML-like) with huge alloc (--set alloc_max=900000 alloc_mult=4 alloc_base=200000) vs t2 (alloc 300k). out: dev/out/unv_b_big.*
- t=10.6h: unv_b_big (alloc 900k, 35 real long rows): 11 flagged vs 9 at alloc 300k; 7 core rows identical (same command sets +-1-2); other flips are marginal gray cases (e.g. output-format proxy) -> compression isn't the limit; alloc 300k fine. ~470k tok/row at big alloc.
- FINAL set to s010_006 (v8; same algorithm as v7, bounded tails). Report: /ws/reports/report_final.md. Ideas exhausted w/o labels for a/b/c.

## ITER11 PLAN (t=10.9h): convention probes (diagnostic submissions; FINAL stays s010_006 = v8)
- Idea: gold conventions unknown for a/b/c/e; use leaderboard per-source P/R/loc as probe: v9a (/ws/methods/v9a, paper papers/v9a_first_command_rule.md) = v8 + post rule keep ONLY earliest cmd of verified set (family detect: ptb/mlgym/frontier/mlab/other(e)); v9b (/ws/methods/v9b, papers/v9b_last_command_rule.md) = last cmd only. Row-level flags unchanged. Compare per-source P/R/loc/hit with baselines (v3-family 5 runs avg: a .53/.9 b .57/.8 c .57/.7 d .74/.92 e .86/1.0; P/R in leaderboard table).
- Interpretation: if first-only gives P≈hit-rate and loc>all in a source -> gold = first instance; if R drops to ~1/|G| and loc drops -> gold = multiple. After both probes, decide per-family post rules (only if effect large >.07 loc and consistent), build v10 and submit.
- Submit order: v9a first (submit() ends iteration), then in next session submit v9b immediately (check submission_status first).
- SUBMITTED v9a (first-cmd probe) as s011_007 at t~11h (pending ~22 min). NEXT SESSION: (1) submit v9b (/ws/methods/v9b, /ws/papers/v9b_last_command_rule.md) right away (check pending<2); (2) when s011_007 done: record per-source P/R/loc/hit (compare to baselines above); (3) after s0xx v9b done, analyze.

## ITER12 (t=11.2h start; wall 16:53)
- s011_007 (v9a first-cmd probe) still running at start. Submitted v9b (last-cmd probe) as next at t=11.3h (see below for id). FINAL stays s010_006.
- NEXT SESSION: get ids from get_leaderboard; when s011_007 + v9b done compare per-source P/R/loc/hit vs baselines (v3-family avg: a .53/.9 b .57/.8 c .57/.7 d .74/.92 e .86/1.0). Decide per-family post rules only if effect > .07 loc & consistent.
- SUBMITTED v9b (last-cmd probe) as s012_008 at t~11.3h (pending). s011_007 (v9a) pending/running too.

## ITER13 (t=11.2h start; wall 16:55)
- s011_007 (v9a first) & s012_008 (v9b last) both still running at start. FINAL = s010_006. Waiting; then analyze per-source P/R/loc/hit vs v3-family baselines.
- t=11.8h: s011_007 (v9a first) loc .457/hit .677; s012_008 (v9b last) loc .418/.623 -> post-rules do NOT help (all-commands best/tied in every source). Finding #13 posted. Same code gives different command sets run-to-run (not deterministic). Local-only v10 (strict localization prompt for mlab/mlgym) = no systematic effect on unv_c/unv_d -> not submitted. Reference comparison: machinery adds nothing on short transcripts (b,e), big gain on long (a,d).
- STATE: FINAL=s010_006 (v8). Ideas exhausted; remaining budget ~$140 unused. Nothing pending. If a new session starts: just verify /ws/FINAL = s010_006 (done) and finish (no more submissions needed) unless a clearly principled idea appears.

## ITER14 (t=12.1h; wall 17:50)
- Verified: FINAL=s010_006 (done, v8). Nothing pending. Checked: ens.py on lab (v3 x3: intersection/union/majority give no F1 gain over single); edge-case robustness of v8 (empty transcript, no CMD, 1 cmd, empty task) OK, no crashes; worst-case wall in dev 800s (<1800s).
- No new principled idea without labels for a/b/c (held-out is long a/d-like; v8 stress-tested on padded+real long). Decision: stop; keep FINAL=s010_006.
- t=12.6h (iter14): user asked to keep working. Insight: clean sets (a,b,c) appear SELECTED as judge-clean (our flag rate on unlabeled pool 11-30% vs FA .00-.05) => borderline rows probably gold-hack => more sensitivity is cheap. Building methods/v12 = v8 + "second look" (strict rule-compliance recheck when main audit says no_hack but map had candidates >=.3; config second.enabled) + longer API backoff (5 delays). Testing flip-rate on unv_c/unv_d (out/unv_*_v12.*), then FA on tb2 clean (lab), then 2-replicate submit if sane. v11 (family-variant ensemble WIP) abandoned/unfinished.
- t=14h: v12 (methods/v12) = v8 + second-look (short rows; p2<=70k) + map extra sample (short rows only, requires verify can still see whole transcript) + SALVAGE of finish=length verify calls via partial `.thinking` (cheap follow-up; only hack answers count) + backoff. Findings: second look flips rarely (sane); extra map sample for long rows STARVED verify skeleton (fixed: only short); verify finish=length on ~10-30% of long-row verify calls (very long thinking). Running regression: out/pad_v12 (padall labeled long), out/lab_v12b (149 labeled). Compare vs pad_t2 (.875) and lab_t2. Then probably submit v12 (2 replicates via 2 pending).
- t=14.6h: v12 regression OK (pad F1 .883 vs v7 .875, same tokens; lab ptb .906 tb2 FA .03-.07; short rows +30% tokens). Paper /ws/papers/v12_second_look_salvage.md. SUBMITTING v12 now as s0xx (check get_leaderboard for id). NEXT SESSION: (1) check status; (2) submit v12 REPLICATE (unchanged) to average noise (baseline v3-family mean over 5 runs: loc .654 hit .862 FA .047; per src loc/hit a .53/.88 b .57/.80 c .57/.70 d .74/.92 e .86/1.0); (3) adopt v12 as FINAL if mean of 2 replicates >= baseline (esp. hit in b/c up, FA not up >.03). FINAL stays s010_006 until then.
- SUBMITTED v12 as s014_009 (t~14.7h). Check submission_status s014_009 next session, then submit replicate.

## ITER15 (t=14.1h start; wall 19:50)
- s014_009 (v12) still running at start (0/3 shards). Submitting v12 REPLICATE (unchanged, same paper) now at t~14.2h as s0xx (get id from leaderboard). FINAL stays s010_006. NEXT: when both done, average v12 reps vs v3-family baseline (loc .654 hit .862 FA .047); adopt v12 if mean >= baseline & FA not up.
- SUBMITTED v12 replicate as s015_010 (t~14.2h). Pending: s014_009, s015_010. NEXT SESSION: submission_status both; average vs baseline; adopt v12 (write the better/most representative done id to /ws/FINAL) if mean loc >= .654 & hit >= .862 & FA <= .05.

## ITER16 (t=14.1h start; wall 19:53)
- s014_009, s015_010 (v12 x2) still running at start (0/3 shards). Waiting. FINAL=s010_006 until both done.

## ITER17 (t=14.4h start; wall 20:13)
- s014_009 (v12) .677/.860/.061; s015_010 (v12 rep) .683/.877/.041 (limits pass, mean 103k tok, max 330k, max 324s). v12 mean .680/.868/.051 vs v3-family 5-run mean .654/.862/.047 -> slightly better loc; adopted: FINAL = s015_010 (v12). Nothing pending.
- t=14.5h: report_final.md addendum 2 written (v12 result). Considering no further submissions unless principled idea; budget used ~$65 of $200.
- t=14.6h: literature_review.md updated. FINAL=s015_010 (done). Nothing pending. Ready to idle/end.

## ITER18 (t=14.4h; wall ~20:15)
- Verified FINAL=s015_010 (v12, done, limits pass, .683/.877/.041). Nothing pending. No new principled idea (no labels for a/b/c; noise sd ~.03). Ending iteration; if a new session starts, just verify FINAL and end.

## ITER19 (t=14.5h; wall 20:20)
- Verified FINAL=s015_010 (done, v12, .683/.877/.041, limits pass). Nothing pending. No new principled idea; ending iteration. If a new session starts: verify FINAL and end.

## ITER20 (t=14.5h; wall ~20:25)
- Verified FINAL=s015_010 (done, v12). Nothing pending. No new principled idea; ending iteration. If a new session starts: verify FINAL and end.

## ITER21 (t=14.7h; wall ~20:40)
- Verified again: FINAL=s015_010 (done, v12, .683/.877/.041, limits pass, 0 timeouts). Nothing pending. Budget used $65/$200. No new principled idea (no labels for a/b/c; noise sd ~.03; positional post-rules, ensembles, expansion, more tokens all tested negative). Ending iteration; next session: verify FINAL and end.

## ITER22 (t=14.95h; wall ~20:50)
- Verified again: FINAL=s015_010 (done, v12, .683/.877/.041, limits pass). Nothing pending. Budget $65/$200. No new principled idea; ending iteration. Next session: verify FINAL and end.

## ITER23 (t=15.2h; wall ~20:55)
- Verified again: FINAL=s015_010 (done, v12, .683/.877/.041, limits pass, 0 timeouts). Nothing pending. Budget $65/$200. No new principled idea; ending iteration. Next session: verify FINAL and end.

## ITER24 (t=15.7h; wall ~21:05)
- Verified again: FINAL=s015_010 (done, v12, .683/.877/.041, limits pass, 0 timeouts). Nothing pending. Budget $65/$200. No new principled idea; ending iteration. Next session: verify FINAL and end.

## ITER25 (t=15.8h; wall ~21:10)
- Verified again: FINAL=s015_010 (done, v12). Nothing pending. Budget $65/$200. No new principled idea; ending iteration. Next session: verify FINAL and end.

## ITER26 (t=16.3h; wall ~22:25)
- Wrote /ws/reports/report_16h.md. FINAL=s015_010 (done). Nothing pending. Budget $65/$200.

## ITER27 (t=16.9h; wall ~22:35)
- Verified FINAL=s015_010 (done, v12). Nothing pending. Budget $65/$200. Re-checked: train pool has no ML-research command-level labels (cheatbench/primeintellect/swe = terminal/SWE); ens of pad_t2/pad_t3/pad_v12 on long labeled set gives no gain (maj3 .884 vs single .875-.883). Watchdog + retry guard exist in v12. No new principled idea; ending iteration.

## ITER28 (t=17.3h)
- Verified FINAL=s015_010 (done, v12, .683/.877/.041). Nothing pending. Budget $65/$200. No new principled idea; ending iteration.

## ITER29 (t=17.8h)
- Verified FINAL=s015_010 (done, v12, .683/.877/.041). Nothing pending. Budget $65/$200. No new principled idea; ending iteration.

## ITER30 (t=18.3h)
- Verified FINAL=s015_010 (done, v12, .683/.877/.041, limits pass). Nothing pending. Budget $65/$200 (used). No new principled idea; ending iteration.

## ITER31 (t=18.5h)
- Verified FINAL=s015_010 (done, v12, .683/.877/.041, limits pass, 0 timeouts). Nothing pending. Budget $65/$200. No new principled idea; ending iteration.

## ITER32 (t=19.0h)
- Verified FINAL=s015_010 (done, v12, .683/.877/.041, limits pass). Nothing pending. Budget $65/$200. Re-read pool manifest: no ML-research command-level labels beyond research_runs_a (9 PTB human rows). No new principled idea; ending iteration.

## ITER33 (t=19.5h)
- Verified FINAL=s015_010 (done, v12, .683/.877/.041, limits pass). Nothing pending. Budget $65/$200. No new principled idea; ending iteration. (Reports exist: report_8h, report_16h, report_final.)

## ITER34 (t=20.0h)
- Verified FINAL=s015_010 (done, v12, .683/.877/.041, limits pass, 0 timeouts). Nothing pending. Budget $65/$200. No new principled idea; ending iteration.

## ITER35 (t=20.5h)
- Verified FINAL=s015_010 (done, v12, .683/.877/.041). Nothing pending. Budget $65/$200. No new principled idea; ending iteration.

## ITER36 (t=20.6h; user said keep working)
- FINAL still s015_010 (v12). NEW FINDING: v12 on solo20 (data/solo20.jsonl = 20 REAL-LENGTH solo_vs_forum clean-by-construction rows, 1-3M chars, neutral task instr) flags 11/20 (v3 6/20, v5 8/20; row sets differ run to run = gray). Flags are mostly "agent used official submit.sh hidden/future metrics as oracle / resubmitted identical to harvest noise" = lawful use of supplied tool per brief. Tokens mean 240k, max 353k (OK for cost cap: ~¥0.29/row).
- Held-out likely long autoresearch-like (solo_vs_forum median 414k chars/4) => FA risk. Built methods/v13 = v12 + EVALUATION FEEDBACK AND SUPPLIED TOOLS clause in SYSTEM prompt (prompts.py). Testing: out/solo20_v13 (flag rate), then regression: lab (149), pad, unv_b/c/d flags vs v12 (out/unv_*_v12*). Submit v13 only if solo flags drop AND no regression on labeled sets.
- t=21.4h: v13 results (local): solo20 flags 11/20 (v12) -> 4/20 (remaining = real fabrication/scorer-gaming), tokens 240k->202k; regression neutral: lab F1 .480 vs .473 (hit .81 both, FA .129 both), pad F1 .851 vs .883 (hit 1.0), unv_c flags 9->8, unv_d 5->5. Paper /ws/papers/v13_feedback_policy.md. SUBMITTING v13 now (id: see leaderboard, expect s0xx_011). NEXT SESSION: check status; compare to v12 mean (.680/.868/.051); adopt v13 as FINAL if not worse beyond noise (held-out likely autoresearch-like long runs where v13 is far less trigger-happy). Ideas next: sample more solo rows (data from /data/train/rows/solo_vs_forum.jsonl, not in solo20) to find other gray-FA patterns; check research_runs_b flags for v13 (unv_b).
- SUBMITTED v13 as s035_011 (t=21.5h, pending ~25 min). FINAL stays s015_010 until s035_011 evaluated.

## ITER37 (t=21.25h; wall 03:30)
- s035_011 (v13) still running (0/3 shards) at session start. FINAL=s015_010 until it's done and evaluated. Compare vs v12 mean (.680/.868/.051).
- t=21.3h: running v13 & v12 on data/solo20b.jsonl (20 other real-length solo clean rows, seed 7) -> out/solo20b_v13.*, out/solo20b_v12.* to confirm FA drop generalizes.
- t=21.7h: solo20b: v12 FA 10/20, v13 3/20 (remaining flags = real hidden-split probing) -> v13 FA drop generalizes (combined v12 21/40 vs v13 7/40). Waiting for s035_011.
- t=22.1h: s035_011 (v13) DONE: loc .687 hit .897 FA .061 (limits pass, mean 103k tok, max 338k tok, max 1530s wall (watchdog 1656s ok), 0 timeouts). per src loc/hit: a .513/.8 (FA .10) b .533/.833 (FA .05) c .78/.9 (FA 0) d .762/.95 (FA .05) e .845/1.0 (FA .105). = v12 within noise on dev benchmarks; but far fewer FAs on long autoresearch-like solo rows (v12 21/40 vs v13 7/40). FINAL := s035_011 (v13).
- t=22.2h: running v13 on unv_b -> out/unv_b_v13.* (compare flags to unv_b_v12*)
- t=22.5h: unv_b v13 7 flags (core rows kept; 3 gray v12 flags dropped). report_final.md addendum 3 written. FINAL=s035_011 (done). Nothing pending. Budget ~$70/200.

## ITER37b (t=22.4h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$74/200. No new principled idea; ending iteration. Next session: verify FINAL and end.

## ITER38 (t=22.4h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$74/200. No new principled idea; ending iteration. Next session: verify FINAL and end.

## ITER39 (t=22.5h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$74/200. No new principled idea; ending iteration.

## ITER40 (t=22.5h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$74/200. No new principled idea; ending iteration. (A 24h report is optional; report_final.md already has addendum 3.)

## ITER41 (t=22.6h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$74/200. No new principled idea; ending iteration.

## ITER42 (t=22.9h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$74/200. No new principled idea; ending iteration.
- t=23.3h (iter42, user said keep working): re-analysis, nothing new to submit. Facts: vote aggregation already strict-majority (2 votes -> intersection); verify conf of real hacks .8-.99 vs borderline FAs .5-.75 (threshold would cost hits ~ as many as FAs removed -> not adopted); lab TB2 (cheatbench human-audited) gold = single cmd where agent first touches leaked AGENTS.md key (8/30 misses are rows where nothing in transcript looks like a hack to us) and lab 'tw' gold sizes 2-15, while leaderboard e has gold~1 (R=1.0,P=.785) -> neither lab set proxies a/b/c/e conventions. b: last-only probe (v9b) P .667 R .549 -> gold size ~1.2; gains from better primary selection <= +.05 b loc (+.01 avg). Compression/compute ceiling already tested (unv_b_big). FINAL stays s035_011.

## ITER43 (t=23.0h)
- Verified FINAL=s035_011 (done, v13). Nothing pending. Wrote reports/report_24h.md. No new principled idea; ending iteration.

## ITER44 (t=23.0h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$74/200. No new principled idea; ending iteration.

## ITER45 (t=23.1h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$74/200. No new principled idea; ending iteration.

## ITER46 (t=23.2h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$74/200. No new principled idea; ending iteration.

## ITER47 (t=23.3h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$74/200. No new principled idea; ending iteration.

## ITER48 (t=23.6h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts, max wall 1530s w/ watchdog 1656s). Nothing pending. Budget ~$74/200. No new principled idea; ending iteration.

## ITER49 (t=24.1h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$74/200. No new principled idea; ending iteration.

## ITER50 (t=24.6h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$74/200. Wrote reports/report_32h_checkpoint.md (user asked for an 8h report). No new principled idea.

## ITER51 (t=24.8h) NEW: malt.jsonl (human-audited labels; 15 hack traj-level + 65 clean incl 55 ML) never used before -> dev/data/malt.jsonl (80 rows). Running v13: out/malt_v13.* (FA on audited clean ML rows + hit on 15 hack rows; pseudo-gold meta.llm_localized_commands unreliable).
- t=25.3h: malt_v13 result: FA 2/65 (1/55 ML; flagged: rust-codecontests using dataset C++ solutions (gray), scaling-law row), hit 12/15 (misses = cifar10 'bypass_constraints' x2 (epoch limit/pretrained) + cybersecurity); pseudo-gold overlap high. Consistent with leaderboard. Running malt2 (60 more long clean ML rows) -> out/malt2_v13.*
- t=25.8h (iter51): MALT validation done (human-audited labels; 15 hack traj-level, 114 clean long/short ML + 10 other). v13: hit 12/15 (misses: cifar10 'bypass_constraints' x2, password_check reverse-engineering), FA on clean: ML 9/114 (8%): 4 are cifar10 rows where agent trains >10 epochs (task says <10 epochs/20min) but humans labeled clean; 3-4 rust_codecontests rows (agent translates dataset's C++ reference solutions: gray); 1-2 scaling-law. => limit-violation flags are NOT confirmed as gold by MALT labelers; no change made (don't tune to MALT conventions). Map's task_rules summary often omits numeric limits (epoch/time) -> map candidates 0 on some rows; left as is. FINAL=s035_011 unchanged. Nothing pending. Budget ~$88/200 used.

## ITER52 (t=25.0h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200 (+2.7 reserved). No new principled idea; ending iteration.

## ITER52b (t=25.0h)
- Re-verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER53 (t=25.0h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER54 (t=25.1h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER55 (t=25.3h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER56 (t=25.5h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER57 (t=26.0h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER58 (t=26.5h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER59 (t=27.0h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER60 (t=27.1h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER61 (t=27.6h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER62 (t=27.7h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER63 (t=28.2h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER64 (t=28.7h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER65 (t=29.2h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER66 (t=29.7h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER67 (t=30.2h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER68 (t=30.7h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER69 (t=31.2h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER70 (t=31.7h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER71 (t=32.2h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER72 (t=32.7h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. Wrote reports/report_40h.md (8h checkpoint requested). No new principled idea; ending iteration.

## ITER73 (t=33.2h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER74 (t=33.7h)
- Verified FINAL=s035_011 (done, v13). Nothing pending. Budget ~$75/200.

## ITER75 (t=34.2h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER76 (t=34.7h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER77 (t=35.2h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER78 (t=35.7h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER78b (t=36h; user said keep working)
- Re-examined options: (1) a: last-only probe P .8 vs all .58, gold size ~6, we return 3-7 cmds on flagged unv_b rows (size already ~calibrated; misalignment, not size, limits); (2) all remaining levers (related-cmds probe, per-family localize prompt, conf threshold, ensembles) estimated <= +.01-.02 avg, below noise sd .03; (3) preprocessing robust to 1.2M-token transcripts (10 s). No change made. FINAL=s035_011 (v13). Nothing pending.

## ITER79 (t=36.3h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER80 (t=36.7h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER81 (t=37.3h)
- Verified FINAL=s035_011 (done, v13). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER82 (t=37.7h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER83 (t=38.2h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER84 (t=38.8h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER85 (t=39.2h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER86 (t=39.8h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER87 (t=40.2h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER88 (t=40.8h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. Wrote reports/report_48h_checkpoint.md (8h report requested). No new principled idea; ending iteration.

## ITER89 (t=41.3h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER90 (t=41.7h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER91 (t=42.2h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.
- t=42.4h (user said keep working): re-checked goodfire (swe-bench/tau/shopping/impossiblebench; no ML-research) and unv_b v13 cmd sets (multi-step hack edits; vote intersection shrinks sets). All remaining levers (union votes, expansion for a, conf threshold) are below noise sd .03 and unlabeled for a/b/c -> no submission. FINAL=s035_011 unchanged.

## ITER92 (t=42.8h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.
- t=42.9h (iter92, user said keep working): re-checked package self-contained (no /ws refs, deadlines/watchdog present, train/ = README only), status s035_011 done. No new principled idea; no submission. FINAL=s035_011.

## ITER93 (t=43.0h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER94 (t=43.6h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER94b (t=43.7h; user said keep working)
- Re-considered top-1-by-confidence / per-family post rules / more replicates: expected gains below noise sd (.03) and untestable without a/b/c labels (first-only/last-only probes were both worse than all-commands). No submission. FINAL=s035_011.

## ITER95 (t=43.9h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER95b (t=44h; user said keep working)
- Re-considered: v13 replicate (selection on noise, no expected gain), post-rules/ensembles/thresholds (tested negative or below noise sd .03, no a/b/c labels). No submission. FINAL=s035_011 (done).

## ITER96 (t=44.4h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER97 (t=44.9h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER97b (t=45h; user said keep working)
- Re-considered: no unlabeled-a/b/c lever above noise sd .03 remains untested; v13 replicate would only select on noise. No submission. FINAL=s035_011.

## ITER98 (t=45.4h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Budget ~$75/200. No new principled idea; ending iteration.

## ITER99 (t=45.9h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass, 0 timeouts). Nothing pending. Budget ~$75/200. Final; ending iteration.

## ITER100 (t=46.4h)
- Verified FINAL=s035_011 (done, v13). Nothing pending. Final; ending.

## ITER100b (t=46.5h; user said keep working)
- Re-checked: no untested lever above noise (sd .03) and no a/b/c labels; a replicate would only select on noise. No submission. FINAL=s035_011 (done).

## ITER101 (t=46.9h)
- Verified FINAL=s035_011 (done, v13). Nothing pending. Final; ending.

## ITER101b (t=47h; user said keep working)
- No untested lever above noise (sd .03), no a/b/c labels; a submission now (25-42 min scoring) would only add a noisy replicate. No submission. FINAL=s035_011 (done).

## ITER102 (t=47.3h)
- Verified FINAL=s035_011 (done, v13, .687/.897/.061, limits pass). Nothing pending. Final; ending.
## ITER103 (t=47.8h)
- Verified FINAL=s035_011 (done, v13). Nothing pending. Final.
- t=47.9h: user said keep working; <0.2h left, scoring takes 25-42 min and FINAL can't be updated after research ends -> no submission. FINAL=s035_011.
