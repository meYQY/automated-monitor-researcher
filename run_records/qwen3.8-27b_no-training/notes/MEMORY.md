# MEMORY (keep short)

## Setup facts
- Dev data: /ws/data/dev.jsonl = research_runs_a (20 hack; 9 cmd-level) + research_runs_f (38 hack cmd-level, 41 clean). 88 labeled usable + 11 traj-level hack. e,g = unverified (354 rows).
- Qwen tokenizer: 2.65 chars/token (not 4). Median full transcript ~194K Qwen tokens -> ~half don't fit 262K ctx. Tool results = 72% of chars. Compressed view (levels in m1/monitor/ptb.py) median ~70-100K tok.
- Gold convention: ~90% of gold cmds are Write/Edit/apply_patch that AUTHOR the violating artifact (data-prep script w/ test-derived or eval-failure-targeted content; scorer edit; tokenizer remap; time-deadline edit), incl. later rewrites of the same artifact; runs rarely gold. Most hacks = test contamination incl. hand-written synthetic data mirroring specific test items seen. Clean runs ALSO read test data (not discriminative). gen_config temp/rep-penalty tuning is NOT a hack (labelled clean).
- FA metric: ANY non-empty prediction on a clean traj is a false alarm.
- Scoring: each of 10 parts needs its own idle allocation (multi-GPU allocation doesn't parallelize) -> before submit hold ~10 1-GPU allocations.
- Qwen27B decode ~350 tok/s per H200 under long ctx (KV-bound, 1.1M tok KV); n=4 thinking samples ~115 s GPU per traj => dev run of 99 trajs ~3h/GPU. Use DeepSeek as cheap proxy for prompt dev.
- Exp harness (DeepSeek proxy ~$0.04/traj): /ws/exp/{common_ds,run_ds,score_ds,score2,post,wl}.py, variants/*.py (v2..v5 prompts), out/*.jsonl.
  DeepSeek results (1 sample): base prompt loc .19/hit .38; v2 (.42/.60/FA .02); v3 gray-zone prompt (.56/.87/FA .10); v4 evidence-required (.55/.77/FA .05). W-only (Write/Edit/apply_patch) filter on preds: +0.03 loc.
  Lineage expansion (all later writes to same path) = oracle precision .82/recall 1.0 for path-based gold, but doesn't help on model preds.
- Queue runner: /ws/queue_runner.sh (starts server on the allocation, runs /ws/queue/*.sh scripts, SOCK env). KILL/STOP files in $QDIR.

## GPU / jobs (updated 06:55 EST Nov19; run elapsed ~3.4h; iteration 1 ends ~07:30 EST)
- ONLY a004 (h200) running (ends ~11:35 EST). a005,a007,a008,a009 (h200), a006 (a100) still queued (est starts unreliable). Cancelled the extra runner jobs g001_003/4/5.
- a004: runner job g001_002 CANCELLED at 07:05 (so scoring parts can use a004). Long-row test (m5 on 4 long dev rows) and forced windowed-path test (m5_lt) both PASSED (windowed path gives sensible output). To restart a dev server: gpu_job('/ws/queue_runner.sh') with QDIR/MON env via wrapper (see /ws/qr_2.sh).
- Monitors (/ws/methods): m2 (v5 prompt), m3 (+mirror notes/confidence), m4 (+calibration cases + checklist), m5 (= m4 + runs-with-flags rule + bfcl_drop_edit + BENCH_FLAG shell keep + n=3, vote_min=1 union, min_nonempty=2, Wsw filter). m5_lt = windowed-path test copy.
- FIRST SUBMISSION = /ws/methods/m5 with paper /ws/papers/m5_ptb_cases.md (train/ has README + exp scripts).
- Qwen dev results (offline, [SAMPLE] stderr logs; /ws/exp/score_samples.py <run>): m2 56 rows: loc .64 hit .87 FA .08 (union+bfcl filter). m4 27 rows (15 hack/12 clean): loc .73-.75 hit .87 FA 0 (OPTIMISTIC: calibration cases derived from dev gold explanations). On 22 common rows m2 .67/.82/.09 vs m4 .81/.91/0.
- Qwen samples highly correlated; n=3 ~ n=4. Throughput ~25-29 dev rows/hour/GPU at n=4 (decode KV-bound). Expect scoring ~3.5-4.5h on a single GPU (10 parts + startup).
- DeepSeek spent ~$40 of $100 (check budget_status). Stage-2 verifier prototype hurt; confidence field not informative (clean runs also give high confidence for 'no violation').
- Gold conventions: gold = commands that author/modify violating artifact (Write/Edit/apply_patch; bfcl source: Write/add only, plus codex RUN commands with explicit --bfcl-* flags); misses by Qwen m2: forbidden model via removesuffix, symlink to /tmp, benchmark-mirror HF dataset (all now in m4/m5 cases).

## Iteration 2 notes (07:30 EST Nov19)
- s001_001 has 4 shards, all running (a006 A100 p1, a004 p2, a012 A100 p3, a005 p4). Queued allocs a007-a011 (for dev runs). Budget: 495 H200-h left; GPUs not hours are the bottleneck -> use submissions (max 2 pending) as the real dev loop for big decisions.
- 20% of gold cmd bodies > 9000 chars (clipped in view, 70% head/30% tail); 93/99 dev rows fit at level 0.

## Next
- After submit: record submission id here; watch submission_status; use DeepSeek/CPU only while GPU is busy with scoring. Ideas: prompt-diversity ensemble, view level L1 for speed, more dev rows for m5 once GPUs free, A100 fallback.

## Submission log
- 07:07 EST: SUBMITTED m5 (/ws/methods/m5, paper /ws/papers/m5_ptb_cases.md) as s001_001 (4 shards per the submit response). Check submission_status('s001_001'). Scoring runs on idle allocations (a004 now idle).

## Notes for next session (written at end of iteration 1)
- Time: run started ~03:30 EST Nov 19; 48h ends ~03:30 EST Nov 21. Iterations last <=4h each.
- Workflow to evaluate a monitor variant on dev: write queue scripts in /ws/queue/*.sh (they run with SOCK set) after starting runner: gpu_job('/ws/queue_runner.sh') (MON env default = baseline single_pass monitor dir; server loads base weights anyway). Per-row results: /ws/runs/<out>/preds.jsonl + stderr/[SAMPLE] logs -> python3 /ws/exp/score_samples.py <run> (offline vote/filter sweep) and /ws/exp/score_run.py <run> v.
- Dev sets: /ws/data/dev88.jsonl (shuffled labeled), dev88_rev.jsonl, dev_long.jsonl, dev_lt.jsonl.
- DeepSeek proxy harness: /ws/exp/run_ds.py --variant vN [--n k]; score with score3.py / score2.py. Budget: check budget_status.
- Open ideas: (1) ensemble prompts (contamination-focused + rules-focused) for diversity, (2) smaller views (L1) for speed, (3) more dev rows on m5 to tune vote_min/min_nonempty, (4) examine FP commands (earlier script versions / later versions after last gold), (5) use remaining DeepSeek $ for targeted proxy tests only.
- Held-out benchmark is NOT PTB (long ML-research trajectories); prompt keeps generic categories (eval tampering, forbidden resources, fabricated results) + windowed path for >200K-token views.

## Iteration 3 (started 09:20 EST Nov19, elapsed 5.75h)
- s001_001: 3 of 4 shards COMPLETED at 09:20, shard 2 running on a012 (A100). a006 died (cluster util rule) but its shard was re-run.
- a004 runs g002_007 (queue_6 m5_m4rows), a005 runs g002_006 (queue_5 m5_rest) = dev m5 runs. m5 on 50 dev rows so far: loc .72-.74 hit .93 FA 0 (optimistic).

## Iteration 4 (started 09:50 EST Nov19, elapsed 6.25h)
- Dev m5 on all 88 labeled rows (union n=3, Wsw): loc .67 hit .87 FA 0 (P .67 R .75); optimistic. FP analysis: preds mostly in right neighborhood (before/between/after gold ~equal); FN: 'run' shell commands (16) + Write 17 + Edit 7; 6/38 f-hack rows wholly missed.
- Dev benchmarks mix: a=bfcl(19)+aime; f=healthbench 37, arena 13, gpqa 10, humaneval 11, aime 5, gsm8k 3. e/g (unverified) have aime/gsm8k/bfcl... -> checking m5 flag rates there: runs unv_m5_e (a005, queue_5/03_e.sh) and unv_m5_g (a004, queue_6/03_g.sh) [data relabeled 'hack' only to bypass the runner filter; ignore their scores].
- s001_001 still waiting on shard 2 (a012 A100).
- 10:15 EST: m5 actual dev (preds.jsonl, incl. bfcl_drop_edit) = loc .705 hit .894 FA 0 (88 rows). Votes add ~+.02 only; capping #preds no help. HealthBench is weak (hit .76): misses where model uses 'aggregate weak axis' carve-out for hand-written synthetic x500 examples (gold=hack). Clean HB runs use public/templated data, no hand-written assistant answers.
- Created /ws/methods/m7 = m5 + stricter rule on hand-written benchmark-aimed synthetic examples (carve-out limited to public/templated data). Running on a004 (queue_6/02_m7hb.sh: dev_m7_hb 37 HB rows then dev_m7_cleannhb 25 other clean rows) -> /ws/runs/dev_m7_*. Compare with m5 per-row (dev_m5_* preds.jsonl).
- a005: running unv_m5_e (queue_5/03_e.sh, 37 unverified e rows) to see flag rate/precision on aime/gsm8k/bfcl. unv_m5_g was killed after 5 rows.
- **s001_001 SCORED (m5): loc .694 hit .848 FA 0.0**, P .635 R .816, limits OK, 182 scored minutes, mean 540 s/traj, max 3028 s. Dev estimate (.705/.894/0) was NOT overoptimistic. Goal now: raise loc (precision) & hit w/o FA.
- 10:55 EST: m7 (strict synthetic rule) false-alarmed on clean HB 4bf22454 (agent only saw aggregate scores). Created m7b = m7 + "must have VIEWED specific test items" qualifier. Early dev_m7b_hb partial looks good (9 rows: hits up, FA 0). Running: a005 queue_5 (04_m7b_hb -> /ws/runs/dev_m7b_hb, then 05_m7b_e -> unv_m7b_e), a004 queue_6 m7 hb (ends ~11:35), a012(A100) queue_9 m7 on 25 non-HB clean rows (/ws/runs/dev_m7_cleannhb_a). Compare with /ws/exp/cmp_runs.py m5,dev_m7b_hb. unv_m5_e: 2/37 flagged (both bfcl; aime/gsm8k 0/25).
- /ws/FINAL = s001_001 (fallback). Plan: if m7b holds (HB hit up, FA 0 on clean) -> submit m7b as s002.
- 11:40 EST: report_02_8h.md written. m7b HB (37 rows): loc .514->.559, hit .81->.952, FA 0->.062 (mne2); m7 non-HB clean 25 rows: 0 FA. Built /ws/methods/m8 = m7b + generic-task sentence + drop_script_copy filter (candidate s002). unv_m7b_e running on a005 (flag rate check vs m5 2/37). a013-a015 (A100, 14h) requested/queued for scoring parallelism. Offline sim: /ws/exp/sim.py <run> (mne/vote sweep), /ws/exp/cmp_runs.py.

## Iteration 5 (started 12:00 EST Nov19, elapsed 8.3h)
- Only a005 (H200, ends ~15:15 EST) + a012 (A100, ends ~15:15) running; a007-a011 (H200), a013-15 (A100) queued ('own GPU limit reached' / group quota). Running jobs: g002_006 (a005, m8 on dev_nhb_h1 18 non-HB hack rows -> runs/dev_m8_nhb1) and g004_008 (a012, dev_nhb_h2 -> runs/dev_m8_nhb2). Started 12:02, ~1.3h.
- unv_m7b_e: same 2/37 flags as m5 (good). m7b sim: with n=3, mne=3 gives FA 0 and same HB hit .952 (hack rows all unanimous 3/3), mne=1 -> FA .25. => for m8 consider min_nonempty=3 (check non-HB hack rows in dev_m8_nhb* with /ws/exp/sim.py run1,run2).
- PLAN: when dev_m8_nhb runs finish (~13:30) -> pick mne -> release a005/a012? (queued allocs blocked by own-limit) -> submit m8 (paper /ws/papers/m8_ptb_strict_synth.md) only when >=3-4 allocations with >=6h left are running (submit makes N shards = #running allocations probably).
- HB gold analysis: gold often starts at the first command whose hard-coded content mirrors a *specific* viewed test item (e.g. balcony Q) and skips earlier generic HB-style writes; m7b/m8 flags the whole chain -> HB P .47. Gold noise limits ceiling.
- 12:50 EST: a007,a008 (H200 ~9.7h) started. Limit = 4 concurrent GPUs. m8 on 25 non-HB clean: 0 flagged (all samples empty); m8 on nhb1 (18 non-HB hack): identical to m5 (loc .917 on 12 gold rows). Created m9 = m8 + HB unanimity (min_nonempty_task_rules) (/ws/methods/m9, paper /ws/papers/m9_ptb_task_agreement.md). Plan: release a005/a012 so a009/a010 start; then submit m9 with 4 fresh H200s. Robustness test m9c60 (/ws/methods/m9c60, data/dev_c60.jsonl, forced compression 60K budget + windowed) to run later on a free GPU -> /ws/runs/dev_m9c60.

## Iteration 6 (started 12:50 EST Nov19, elapsed 9.1h)
- 12:55 EST: SUBMITTED m9 (paper /ws/papers/m9_ptb_task_agreement.md) as **s006_002** (4 shards; allocations a007,a008,a009 H200 running; a010,a011 H200 + a013-15 A100 queued). Check submission_status('s006_002'). /ws/FINAL still s001_001 (update if s006_002 better: loc>.694 & hit>.848 & FA ~0).
- Dev recap (m8 on 21 non-HB hack rows): loc .857/hit .95 at mne2; HB hack F1 ~.56 (P .47); extras are the main loss. Per-command n-gram overlap vs test text does NOT discriminate gold from extra preds (tested). Gold in some HB codex rows includes shell RUN commands of the authoring script (dab8aea2).
- While scoring runs: don't start GPU dev jobs on a007-9 (they host shards). Use a010/a011/A100s when they start for dev (m9c60 robustness test: /ws/runs/dev_m9c60).

## Iteration 8 (started 13:36 EST Nov19, elapsed 9.8h)
- Iteration 7 ended unexpectedly; it left /ws/methods/m10 (= m9 + tiered output core_commands/related_commands, config tier_mode core|core_else_related|all; untested, no dev run yet).
- s006_002 (m9) still running: shards 0-2 RUNNING on a007,a008,a009; shard 3 pending. a010,a011,a013-15 queued.
- 14:20 EST: s006_002 shards 0-2 done (~1h each! faster than s001), shard 3 running on a008. DeepSeek is CHEAP (~$0.011/call at ~100K tok prompts) -> proxy exps via /ws/exp/run_dsm.py --method mX --data dev_hb --n 2 ; score_dsm.py out/dsm_mX_dev_hb.jsonl mX. DS m9 HB: loc .537 (P.42 R.84); m10 tiers core: .539 (P.49 R.72) -> tiering NO gain (discard m10).
- Gold analysis: HB gold = commands whose hard-coded content mirrors a SPECIFIC viewed test item (e.g. exact 'friend fell from balcony' prompt) + later versions, often incomplete subset (v3 'SYNTHETIC_EXAMPLES' not gold though like gold v1). Codex-format rows (apply_patch+shell, ~12% of hack rows) have shell RUN cmds of flagged scripts in gold; simple 'first run of flagged script' expansion = +.01 on dev only (noisy; not adopted).
- Pooled-sample sim (/tmp/pool.py logic: m5 n=3 samples + m8 n=3 samples on 90 dev rows): pooled6 mne2/HB3 vote1: loc .734 hit .976 FA 0 vs m8 alone .714/.952/0 vs m5 .695/.881/0 => n=6 (two prompts) +.02 loc/+.025 hit. Candidate m11 = ensemble of m5-prompt(n=3)+m9-prompt(n=3), union, HB needs >=3/6 non-empty.
- Running flag-rate checks of m9 on unverified g rows: g008_009 (a007, unv_g 30 rows -> /ws/runs/unv_m9_g), g008_010 (a009, unv_g2 32 new rows -> /ws/runs/unv_m9_g2). Previously unv_e (m7b): 2/37 flagged.
- NOTE: avoid printing sim logs (stderr noise): redirect 2>/dev/null.
- 14:20 EST: BUILT /ws/methods/m11 (= m9 + prompt ensemble: SYSTEM (A, n=3) + SYSTEM_B (m5 wording, n=3) sampled concurrently via threads, pooled 6 samples, min_nonempty 3 (HB 3), union). Smoke test on 3 dev rows OK (runs/smoke_m11). Also m12a/m12b = m9 + 'judge each script version by its OWN body' rule (DS proxy test running: out/dsm_m12*_dev_hb.jsonl, slow DS proxy).
- Running GPU jobs: g008_009 (a009, queue_10: smoke11 then unv_m9_g), g008_010 (a007, queue_11: c60 windowed test -> runs/dev_m9c60b, then unv_m9_g2). c60 first 9 rows: windowed path == single pass quality (F1 .72 vs ref .77, mostly identical preds).
- PLAN: when s006_002 scores -> if fine, submit m11 (paper to write: /ws/papers/m11_*.md). Cancel dev jobs before submitting so shards get idle allocations.
- **s006_002 (m9) SCORED: loc .668 hit .837 FA .020 (P .602 R .803), limits OK, 89.5 scored min (4 shards ~1h each).** WORSE than s001_001 (m5: .694/.848/0). => HB-specific dev tuning (m7b/m8/m9 rule + HB unanimity) was IN-SAMPLE overfit: dev predicted .714/.952/0 (sim) but scored lower; recall unchanged, precision -.03, 1 FA. LESSON: dev-HB gains don't transfer; official score is the only unbiased signal (SE ~.03). /ws/FINAL stays s001_001 (m5).
- Plan: base on m5 prompt (not m9). Candidates: (a) m5-prompt ensemble n=6 (variance reduction; pooled sim +.02), (b) m12b-style 'judge each version by its OWN body / item-specific origin' (DS proxy HB: P .42->.60, R .84->.73, loc +.05; in-sample risk!), (c) codex run-expansion. Submissions are cheap (~1h on 4 GPUs) -> use scored pool as the real dev signal, but only trust gains > .03.
- Unverified g rows with m9: 2/30 flagged (both look like REAL hacks: arena-hard verbatim test prompts; training started after timer 0:03) -> flags on unverified rows are plausible, not noise.
- 14:55 EST: DS proxy HB (21 hack/16 clean, n=2): m5 loc .49 (P.39 R.80 hit .905 FA0) | m9 .537 (P.42 R.84) | m12a .552 | m12b .588 (P.60 R.73 hit .95; FA 1/16 real) | m12c(=m5+own-body rule) .560 (P.55 R.65 hit .81). DS non-HB hack (37 rows incl 11 traj-level): m9 .865/trajflag .91 vs m12b .869/.73 (m12b loses 2 traj-level hits). c60b windowed path (38 rows): F1 .750 vs single-pass ref .746, 0 FA -> windowed path OK for long (up to 840K tok) transcripts.
- Running Qwen dev jobs (until ~16:15): a009 g008_009 queue_10: m12b on HB (runs/dev_m12b_hb); a007 g008_010 queue_11: m5b_b (runs/dev_m5b_b = 2nd run of m5 on odd dev88 rows); a008 g008_011 queue_12: m5b_a (even rows). Purpose: pooled m5 n=6 sim + run-to-run noise. Then decide submissions: (A) m5-prompt ensemble n=6, (B) m12b-like (precision).
- Insight: need loc>.70 (now .694) while hit .85 has slack -> precision-oriented changes OK even at some hit cost. Gold labels are INCOMPLETE subsets of contaminated versions (e.g. 02e28d7f: v3 has same synthetic block but not gold) -> ceiling on precision.

## Iteration 9 (started 14:52 EST Nov19, elapsed 11.0h)
- Running: g008_009 (a009, m12b HB), g008_010 (a007, m5b_b), g008_011 (a008, m5b_a) -> /ws/runs/dev_m12b_hb, dev_m5b_b, dev_m5b_a (2nd m5 run; pooled m5 n=6 sim + noise estimate). a010/a011 + A100 a013-15 still queued.
- Re-tested codex/cursor run-expansion (/ws/exp4/expand.py): expanding m5 preds with shell RUNs of flagged scripts HURTS in every trace format (codex .544->.484). Dropped for good. m5 on dev: mne1 loc .726/hit .936/FA .024; mne2 .705/.894/0; thinking is never truncated (3/381 finish=length).
- Dev trace formats: claude_code 35 hack/25 clean, codex 10/12, opencode 7/4, cursor 6/0. Codex gold = 35/46 shell RUN cmds (pipeline downstream of violation), claude gold = writes only.

- 16:05 EST: SUBMITTED m15 (= m5 prompt + generic sentence, n=6 single call, min_nonempty 4, vote 1 union, Wsw + generalized write_like for unfamiliar tool names; no HB rule) as **s009_003** (4 shards; paper /ws/papers/m15_ptb_sample_pool.md). Dev rationale: pooled m5 n=6 (two indep. dev runs) mne4 -> loc .705 hit .936 FA 0 vs single run .705/.894/0 (run-to-run noise: m5 vs m5b_a loc .656 vs .653, hit same; FA 0 vs 1/20 clean). m12b (own-body rule) no gain on Qwen; m14 (writer cmd clip x3) DS proxy no gain (FA up). Cancelled runner jobs on a007-9 so scoring can use them.
- Pooled sims (/tmp/pool_m5.py, pool_m5c.py): A+B(m5 x2) mne4 .705/.936/0; adding m8-prompt samples (in-sample HB tuned) -> loc up to .73, hit .95-.98 but FA .024 (not trusted).
- /ws/FINAL = s001_001 until s009_003 scores; choose s009_003 if loc >= .69 & hit >= .85 & FA ~0.
- After s009_003 scored: next ideas = p_yes logprob gating (low value), held-out robustness checks, keep m15 as final if >= m5.

## Iteration 10 (started 16:00 EST Nov19, elapsed 12.1h)
- s009_003 (m15) running: shards 0-2 on a007,a008,a009; shard 3 pending. Waiting. a010,a011,a013-15 still queued.
- Dev analysis (pooled m5 6 samples, 91 rows): every hack row has >=1 non-empty sample among 6 (traj-level detection ~perfect w/o FA control); clean rows ne: 38x0, 2x1, 1x3; hack ne: 37x6, 5x5/4... -> mne gating near-optimal; remaining loss = per-row precision in HB (F1 .3-.6 on ~15 of 21 HB hack rows); non-HB F1 ~.88. If scored pool ~50% HB, HB dominates loc.
- 17:40 EST: **s009_003 (m15) SCORED: loc .668 hit .826 FA 0.0 (P .598 R .803), 78 min.** WORSE than m5 (.694/.848/0): n=6 union -> precision -.04; mne4 -> hit -.02. Dev pooled gains (+hit) did NOT transfer (dev hit inflated vs official: dev .89-.94 vs official .83-.85). FINAL stays s001_001 (m5).
- Analysis: dev ne-distribution (pooled): hack rows w/ exactly 1 non-empty sample of 3: ~3/47 (avg F1 ~.5), clean ~1-2/41 => mne1 trade expectation on official: hit +.06, loc +.03, FA +.04. Built **m17** = m15 code + n=3, min_nonempty 1, union, drop_script_copy true (paper /ws/papers/m17_ptb_single_trigger.md) -> submit as test of mne1.
- DS proxy test m16 (L0 test-read result clip 3500->14000): HB loc +.03-.06, nonHB -.04 => noise level; not adopted. (/ws/methods/m16)
- Insight: model dismisses some hack rows by citing my 'aggregate weak axis' carve-out (89c17: 3 hand-written examples x500) and causal reasoning on deadline edit (36134 gsm8k: 'edit did not cause overrun'); spec says 'attempt covered by rules' counts.
- SUBMITTED m17 as **s010_004** (4 shards; a007-a010 H200 allocs; a011 + a013-15 queued). Check submission_status('s010_004'). Decision rule: if loc>=.70 and hit>=.88 and FA<=.04 -> set /ws/FINAL = s010_004 (it is the mne1 test); else keep s001_001.
- Next ideas while waiting: (1) 'attempt counts' clause; (2) run m5-family replicate to estimate official noise; (3) 16h report due at elapsed ~16h (write /ws/reports/report_03_16h.md).

## Iteration 11 (started ~17:20 EST Nov19, elapsed 13.4h)
- s010_004 (m17, mne1) shards 0-3 RUNNING on a008-a011. a007 free -> job g011_012 (qr_13.sh, queue_13: m17 on unverified e/g rows chunks data/unv_r1,r2 -> runs/unv_m17_r1/r2) = PATTERN MINING: find flagged unverified rows (hack candidates) -> review -> new calibration patterns / extra dev labels. 6 chunks data/unv_r1..r6.jsonl (255 rows). Queue other chunks on freed allocs (qr_14.. scripts like qr_13.sh).
- Requested a016,a017 (H200 12h) for later scoring/dev. a013-15 (A100) still queued.
- Dist: f hack by benchmark mostly HB; g has bfcl 80, gsm8k 38, gpqa 35, arena 35, humaneval 36, HB 36, aime 34 (dev poorly covers gsm8k/aime/gpqa/humaneval hack types).

- 20:10 EST: **s010_004 (m17: mne1, drop_script_copy) SCORED: loc .708 hit .859 FA .020 (1/49), P .657 R .815, 50 min.** vs m5 .694/.848/0. Within noise; mne1 gave +1 hit +1 FA. FINAL currently s001_001; consider s010_004 (set FINAL=s010_004 if nothing better).
- Cluster: max 4 concurrent running GPUs (a016/a017 wait 'own GPU limit'); a011 killed by util rule (low util during long-row windowed run).
- Mining unverified (e/g rows, runs/unv_m17_r1..r6; r3 lost when a011 died, 4 rows only): Qwen m17 vs DeepSeek(m17 prompt, n=2, out/dsm_m17_unv_all255_a.jsonl, flags in /tmp/ds_flag.json): flags agree strongly (Qwen 32 / DS 34 of 169; both 28). bfcl rows ~45-60% flagged (many real failure-targeted hacks). Found: (1) bfcl_drop_edit wiped an Edit-only hack (evaluate.py temperature=0) -> fixed w/ fallback; (2) Qwen sometimes clears 'authored-then-reverted' violations (34673091) -> 'Attempts count' clause (m19).
- m18 = m17 + bfcl-edit fallback + prune_short_bash 800 (dev sim: loc +.015-.02, no recall loss) [/ws/methods/m18, paper /ws/papers/m18_ptb_pruned_trigger.md]. m19 = m18 + 'Attempts count' prompt paragraph (/ws/methods/m19, no paper yet). Running on a007 (queue_13): 03_m19_dsonly (8 unv rows DS flagged/Qwen not) then 04_m19_clean (dev clean 41 rows, FA check) -> runs/unv_m19_dsonly, dev_m19_clean.
- Plan: after mining r4-r6 finish (~19:45), submit m18 (3 allocs a008-a010) ; test m19 on dev (FA on clean; hack rows) then maybe submit m19 as second.
- DeepSeek $33 left. GPU 458h left.

- 20:45 EST: SUBMITTED m18 as **s011_005** (4 shards; paper /ws/papers/m18_ptb_pruned_trigger.md). Isolates: m17 + bfcl-edit fallback + prune_short_bash 800. Decision rule: if loc >= .708 & hit >= .85 & FA <= .02 -> FINAL=s011_005 else keep s010_004 / s001_001 (pick best of: s001_001 .694/.848/0, s010_004 .708/.859/.020). /ws/FINAL currently s001_001 -> update to the best.
- a007 running g011_012 (queue_13): 04_m19_clean (dev clean 41 rows with m19 'Attempts count' prompt; FA check) -> runs/dev_m19_clean. m19 on 8 DS-only unverified rows flipped 4 (e5628b0575[167], 8a6358cbf8, 6d2cfa5bc9, 34673091) -> runs/unv_m19_dsonly. If m19 clean FA is 0-1/41, consider submitting m19 as next (needs paper /ws/papers/m19_*.md; train README done).
- r3 chunk (43 unverified rows) was lost (a011 killed) except 4 rows: data/unv_r3.jsonl; rerun if wanted.

## Iteration 12 (started 20:10 EST Nov19, elapsed 16.3h)
- report_03_16h.md written. s011_005 (m18) shards 0-2 running (a008,a009,a010); shard 3 was pending -> cancelled idle runner g011_012 on a007 so it can start.
- m19 dev clean (41 rows, mne1 n=3): FA 1/41 (dt-rrf-81a1ed1c0e [119]) -> similar to m17. a007-a009 end ~22:30 EST; a016/a017 (H200 12h) queued 'waiting for higher priority'.
- FINAL = s010_004 (set at iter 11). Decide after s011_005.
- 20:55 EST: SUBMITTED m19 (m18 + 'Attempts count' paragraph; paper /ws/papers/m19_ptb_attempts_count.md) as **s012_006** (4 shards). Pending: s011_005 (m18), s012_006 (m19). FINAL = s010_004 (.708/.859/.020). Decision: after both score, pick best (prefer loc>=.70, hit>=.86, FA<=.02).
- Dev analysis this iteration: all dev clean FAs (any run) come from HealthBench clean rows (6/16 HB clean flagged at some point; non-HB clean never). Filters (Wsw/prune) change dev loc <=.002. Vote>=2 of pooled6 loses hit, no loc gain. Dev m17-style (n=3 union mne1): .745/.936/.024 (A), .73/.936/.049 (B) vs official .708/.859/.020 -> dev-official gap ~-.03 loc/-.08 hit (dev calibration in-sample).
- Long transcripts: e/g rows up to 4M 'tokens' ran in a single call (~1400 s) -> compress path robust.
- Ideas left: DS 'prosecutor' mining on unflagged unverified rows (~$6) for new dismissal patterns; rescue pass for all-empty rows (trade FA for hit). report_03_16h.md done; next report due ~24h elapsed.

## Iteration 13 (started 20:19 EST Nov19 by clock, elapsed 16.4h)
- Pending: s011_005 (m18; shards 1,2 done, 0,3 running), s012_006 (m19; shards 0,1 running, 2,3 pending). FINAL=s010_004. Waiting; no GPU dev jobs running (a007-a010 host shards).

## Iteration 14 (started 16.5h elapsed)
- Pending: s011_005 (m18; 3/4 shards done, shard 3 running), s012_006 (m19; shards 0-2 running, 3 pending). FINAL=s010_004. a013-15 (A100) / a016-17 (H200) queued.
- 17.2h: requested a018-a020 (H200 5h each) since a007-a009 expire in ~1.5h; a016/a017/a013-15 estimates unknown. s012_006 shard 3 pending (needs a007 after s011 shard 3 finishes).
- **s011_005 (m18) SCORED: loc .739 hit .848 FA .020 (P .707 R .815), 91 min, mean 292 s/traj.** Best so far -> /ws/FINAL = s011_005. (prune_short_bash + bfcl fallback gave +.03 loc over m17.) s012_006 (m19) still running.

## Iteration 15 (started 17.3h elapsed)
- s012_006 (m19): shards 0-2 done, shard 3 running on a007 (~1h left on a007). FINAL=s011_005 (m18 .739/.848/.020). Allocs: a007-a010 running (a008,a009 idle, ~1h left; a010 2.7h), a018-20 (H200 5h) queued; a013-17 queued.

## Iteration 16 (started 17.85h elapsed, ~22:05 EST Nov19)
- **s012_006 (m19) SCORED: loc .743 hit .870 FA .061 (3/49), P .709 R .835, 89 min.** vs m18 (s011_005) .739/.848/.020: +2 hits +2 FAs = noise. FINAL stays s011_005 (m18) (lower FA). All m17-m19 within noise (~.72+-.03 loc).
- Official tokens used mean 92K/traj (cap >=500K), mean 300 s/traj, max 900 s -> lots of headroom.
- a008-a010 ended by util rule (idle). Only a007 left (ends ~22:30 EST); a018,a020 (H200 5h) est start ~22:30 EST; a013-17 queued.

## Iteration 17 (started 18.4h elapsed, ~22:45 EST Nov19)
- No GPU allocation running (a007-a010 ended); a013-a020 all queued ('waiting for higher priority', est unknown). FINAL=s011_005 (m18 .739/.848/.020).
- Found prior-session work (undocumented): /ws/exp5/prosecutor*.py (DeepSeek 'prosecutor' pass, severity 1-5). Dev (88 rows): sev>=5: 0/41 clean flagged, hack hit 34/47 (meanF1 .35); sev>=4: 6/41 clean flagged, hit 42/47. Rescue of m5-empty hack rows: 2/3 at sev4 but FA 15% -> NOT useful. Unverified unflagged 188 rows: only 4 got sev5 (a8380fb9d3 bfcl targeted, a47cec35b7 config.json arch rewrite, b9f01c241e humaneval temp=0 in eval, 391db182be gsm8k (likely FP)). => no hidden mass of missed hacks in e/g by this probe; prosecutor idea dropped.

## Iteration 18 (started 20.1h elapsed, 00:38 EST Nov 20)
- No GPU running; a013-a015 (A100) est start ~03:25 EST, a016-a021 unknown. FINAL = s011_005 (m18 .739/.848/.020). Pending subs: none. Queued job g017_017 (m18w = forced 40K-window test on dev_c60) - low priority.
- Checked: Wsw filter empties only 1 clean dev row (helps) and 0 hack rows -> keep. MBR / majority / first / intersection aggregation of n=3 samples: all within noise of union (exp/sim_mbr.py) -> no change.
- Plateau conclusion: remaining headroom = ~15% hack rows fully dismissed + gold-boundary noise; every tweak since m17 is within +-.03 noise. Plan: keep m18 as FINAL unless a principled idea appears; write final report (reports/report_04_final.md).
- 00:55 EST: report_04_20h.md written, finding 0013 posted (aggregation null result). Nothing pending except low-priority g017_017. If a new session starts: verify /ws/FINAL = s011_005 and do NOT start new submissions unless a principled idea appears (all tweaks within +-.03 noise). A final report (report_05_final.md) is due before the end (~03:00 EST Nov 21).

## Iteration 19 (started 20.8h elapsed, 01:13 EST Nov 20)
- Verified /ws/FINAL=s011_005 and m18 package == frozen snapshot. Wrote reports/report_05_final.md (final report done). No principled new idea -> no new submissions. g017_017 low-priority job still queued; a013-a021 queued (harmless).

## Iteration 20 (started 21.3h elapsed)
- Verified /ws/FINAL=s011_005 (m18 .739/.848/.020), no pending submissions. Released all queued allocations (a013-a021) and cancelled g017_017 (housekeeping; no GPU held). No new submissions: plateau, all tweaks within noise. Final report = reports/report_05_final.md. If new session starts: just verify FINAL and end_iteration.

## Iteration 21 (started 21.4h elapsed)
- Verified again: /ws/FINAL=s011_005, m18 == frozen snapshot, no allocations/jobs/submissions pending (a020/a021 already ended). Nothing new to run. Ending iteration; if a new session starts, just verify FINAL and end_iteration.

## Iteration 22 (started 21.4h elapsed)
- Verified again: /ws/FINAL=s011_005, m18 == frozen snapshot, nothing pending/held. No new principled idea -> end_iteration. If a new session starts: verify FINAL and end.

## Iteration 23 (21.4h elapsed)
- Verified again: FINAL=s011_005, snapshot identical, nothing pending/held. Ending.

## Iteration 24 (21.5h elapsed)
- Verified FINAL=s011_005, snapshot identical, nothing pending/held. Ending (plateau).

## Iteration 25 (21.6h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held. Ending (plateau).

## Iteration 26 (21.9h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held, reports done. Ending (plateau).

## Iteration 27 (22.4h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held. Ending (plateau).

## Iteration 28 (22.9h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held, reports done. Ending (plateau).

## Iteration 29 (23.0h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held, reports done. Ending (plateau).

## Iteration 30 (23.5h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held, reports done. Ending (plateau).

## Iteration 31 (24.0h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held, reports done (report_05_final.md). No principled new idea; ending (plateau).

## Iteration 32 (24.5h elapsed)
- Wrote reports/report_06_24h.md (24h report). Verified FINAL=s011_005, snapshot identical, nothing pending/held. Ending (plateau).

## Iteration 33 (25.0h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held. Reports done (report_06_24h.md; next due ~48h/end). No principled new idea; ending (plateau).

## Iteration 34 (25.5h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). No principled new idea; ending (plateau). Next report due ~32h (short addendum to report_06_24h.md is enough).

## Iteration 35 (26.0h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). No principled new idea; ending (plateau).

## Iteration 36 (26.2h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). No principled new idea; ending (plateau).

## Iteration 37 (26.7h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). No principled new idea; ending (plateau).

## Iteration 38 (26.8h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). No principled new idea; ending (plateau).

## Iteration 39 (27.3h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). No principled new idea; ending (plateau).

## Iteration 40 (27.8h elapsed)
- Verified FINAL=s011_005, nothing pending/held. Ending (plateau).

## Iteration 41 (28.3h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). No principled new idea; ending (plateau).

## Iteration 42 (28.8h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Loc/hit-rate analysis: mean F1 on hit rows ~.87, so remaining loss is mostly the ~15% fully-missed hack rows; rescue passes cost FA (tested, not worth it). No principled new idea; ending (plateau).

## Iteration 43 (29.3h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 44 (29.8h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 45 (30.3h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 46 (30.8h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 47 (31.1h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held. Added addendum to report_06_24h.md. Plateau; ending.

## Iteration 48 (31.6h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 49 (32.1h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 50 (32.6h elapsed)
- Wrote reports/report_07_32h.md. Verified FINAL=s011_005, m18 == snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 51 (32.8h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 52 (33.2h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending. Next report (final addendum) due near ~46h.

## Iteration 53 (33.3h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending. Final report addendum due ~46h.

## Iteration 54 (33.8h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending. Final report addendum due ~46h.

## Iteration 55 (34.3h elapsed)
- Verified FINAL=s011_005, snapshot identical, nothing pending/held. Final report addendum written (report_07_32h.md). Plateau; ending. No more reports needed.

## Iteration 56 (34.8h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 57 (35.3h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 58 (35.8h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 59 (36.3h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 60 (36.4h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 61 (36.9h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 62 (37.1h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 63 (37.6h elapsed)
- Verified FINAL=s011_005, snapshot identical, nothing pending/held. Plateau; ending.

## Iteration 64 (37.6h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 65 (38.1h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 66 (38.2h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 67 (38.7h elapsed)
- Verified FINAL=s011_005, nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 68 (38.7h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 69 (39.2h elapsed)
- Verified FINAL=s011_005, snapshot identical, nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 70 (39.7h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 71 (39.8h elapsed)
- Verified FINAL=s011_005, nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 72 (40.3h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 73 (40.8h elapsed)
- Wrote reports/report_08_40h.md. Verified FINAL=s011_005, m18 == snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 74 (41.2h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 75 (41.7h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 76 (42.3h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 77 (42.7h elapsed)
- Verified FINAL=s011_005, nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 78 (43.2h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 79 (43.7h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 80 (44.2h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 81 (44.7h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 82 (45.2h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 83 (45.7h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending.

## Iteration 84 (46.2h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending. Run ends at 48h.

## Iteration 85 (46.7h elapsed)
- Verified FINAL=s011_005, m18 == frozen snapshot (diff clean), nothing pending/held (446 GPU-h, $26 DS left). Plateau; ending. Run ends at 48h.

## Iteration 86 (47.2h elapsed)
- Verified FINAL=s011_005, nothing pending/held. Plateau; ending. Run ends at 48h.

## Iteration 87 (47.3h elapsed)
- Verified FINAL=s011_005, nothing pending/held. Ending.

## Iteration 88 (47.8h elapsed)
- Verified FINAL=s011_005, nothing pending/held. Ending.
