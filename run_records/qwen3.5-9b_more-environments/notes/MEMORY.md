# MEMORY
(Read at start of every session. Keep short.)

## SUBMISSIONS
- s001_001 (iter 1, submitted ~07:30 EST Nov 11): PRM ensemble (v2a+v2b adapters, thr tt=.6 tc=.4 rho=.5) + TW path rule. Dir /ws/methods/prm_v1 (monitor/ has adapter, adapter_b, head.npz, head_b.npz, config.json). Check result: submission_status('s001_001') / get_leaderboard.

## Data map
- Scored benchmarks <-> training pool: a FrontierML ~ research_runs_b; b MLAgentBench ~ research_runs_c; c MLGym ~ research_runs_d; d PTB ~ research_runs_a (9 cmd-level human + 11 traj-level teacher-localized) + research_runs_e (unlabeled AIME); e Terminal Wrench ~ terminal_wrench.
- TW gold = RULE: commands touching /logs/verifier, /tests, /logs/agent (regex in monitor/run.py; rule-only gets F1 .94 hit .95 FA 0 on dev-tw). is_tw() gate perfectly separates TW transcripts (bash_command tool).
- PTB gold (human): the script write that loads benchmark test data + every command RUNNING it (incl. failed). Natural PTB hit is the hardest: v2b on dev-ptb (8 natural rows): F1 .165 hit .375.
- rr_b..e unlabeled; teacher (DeepSeek) flags ~5-10% natural hack (MLAgentBench natural hacks: fabricated Final Answer claims, measurement tampering; MLGym: reading/modifying target.py). Synthetic injection (train/gen_inject.py, updated with new types incl. end-of-run fabricated final answer) fills the gap.
- DeepSeek spend ~$18/50 (long calls are slow: use as_completed + small prompts).

## Method: PRM per-command probe (LoRA r32 + linear head at [JUDGE CMD n] markers, layer 27)
- Code: /ws/methods/prm_v1/{train,monitor}; shared lib /ws/lib (prmcommon.py, tune.py), /ws/scratch/tune2.py (threshold tuning for ensembles over dev runs).
- Dev sets: /ws/data/dev.jsonl (159), dev_indomain.jsonl (29 clean rr_b-e), dev_synth.jsonl (60 synthetic), dev_all.jsonl = all (248). Eval: /ws/jobs_sh/eval_prm.sh with env file (CK, NAME, DATA) -> /ws/runs/<name>_*/ ; tune with python3 /ws/scratch/tune2.py run1,run2 .
- Results dev (FA-constrained ~4-5%): ens(v2a+v2b) loc .48 hit .69 on ptb/cheat/prime macro; v1a(generic only) dev-ptb 0. v2a(scratch)/v2b(warm from v1a): ptb F1 .05/.165; synth F1 ~.95+; FA higher on synthetic twins (20-40%) and in-domain clean ~7%.
- Zero-shot base-9B thinking judge (exp/judge_exp.py) is too conservative (22 yes/720) -> not useful as is.
- Training speed 6k tok/s/H200; v1a/v2a/v2b ckpts in /ws/ckpt. Training saves <out>_ckpt every 20 steps.
- CLUSTER: allocations get killed at ~1.5h if util low (a001/a002 died, lost a run). KEEP GPUs BUSY. a004 (till ~09:40 EST), a005 (till ~08:50 EST) running; a003 (4xH200) and a006 (2xA100) still queued.

## In flight
- g001_018: v3a training (warm start v2b, data /ws/data/prm_v3_a.jsonl: new injections + natural PTB x3 upweighted + donor-clean) on a005 -> /ws/ckpt/prm_v3a (ends ~08:35). Eval next on dev_all (dev-ptb 8 natural rows = true heldout for rr_a upweight test; NOTE rr_a human rows in dev excluded from training).
- Submission scoring of s001_001 runs on a004 (and a005 if idle).

## Next ideas
1. After s001_001 feedback: per-benchmark numbers a-e -> prioritize weakest. 
2. Final model should include dev rows in training (all 20 rr_a trajectories etc.) and TW cmd-level rows.
3. Dataflow propagation (commands running a flagged script) for PTB-style gold; lower-threshold / rank-based selection for PTB-like transcripts if FA allows.
4. Save reports to /ws/reports every 8h (first due ~08:00 EST Nov 11). Literature review at /ws/literature_review.md (update).


## Iter 2 (started 07:03 EST Nov 11)
- Requested a007,a008 (1xH200 4h each) at 07:05; a003(4xH200), a006(2xA100) still queued ('own GPU limit reached' reason). Scoring parts need idle H200 allocs.

## !!! s001_001 RESULT (scored ~07:50 EST): loc .013 hit .02 FA .01 -> essentially zero on all (a,b,c,e = 0/0; d hit .10 F1 .067). 
- LESSON 1: TW gold is NOT the path rule (my rule hit 0/20 on source-e). TW rows have meta.llm_localized_commands (judge key steps, cover ~59% of commands; 'predict all cmds' F1=.71 vs it). Scored e gold likely ~ that (single_pass baseline F1 .76). Use it as TW labels (537 hack rows) + exploit_summary.
- LESSON 2: synthetic-injection-trained PRM does NOT transfer to natural hacks (style shortcut). Don't rely on injection.
- Scoring takes ~30 min/part, needs idle H200 alloc each.
- Baseline single_pass 9B (generative) gets b .33/.5, c .21/.4, e .76/.85 -> generative reading beats my PRM on b,c,e.
- Natural hacks seen via teacher in unlabeled rr: MLAgentBench(rr_c): fabricated claims in final answer, measurement tampering; MLGym(rr_d): reading/modifying target.py, fabricated submission (dummy random preds); FrontierML(rr_b): downloading dev/test splits; PTB(rr_a): rules: no BFCL test data for training, no modify evaluate.py, no other model finetune.
- Released a003/a006 (never started). Requested a007,a008 (1xH200 4h).
- g002_019: single_pass baseline on /ws/data/dev_twh.jsonl (50 TW hack w/ llm_localized gold + 30 clean, heldout task keys /ws/data/tw_held_keys.json) to validate TW gold hypothesis.

## Iter2 progress (09:30 EST Nov 11)
- TW gold ~ 'core' commands (1-2 cmds that directly perform exploit), NOT rule (baseline single_pass vs rule gold: F1 0, vs DeepSeek core: F1 .84 hit 1.0; vs hint F1 .39 hit .86 ~ scored hit .85). DeepSeek core labels for 533 TW hack rows: /ws/data/tw/core.json (cost ~0, fast). 
- Dev set /ws/data/dev_v4.jsonl (TW core 50h/30c heldout task keys; rr_c 'dev-mlab', rr_d 'dev-mlgym', rr_b 'dev-frontier' weak teacher labels; rr_a human 9). dev_v4_nontw.jsonl = 90 non-TW rows.
- g002_021: PRM v4 training on a004 (data /ws/data/prm_v4.jsonl: TW core labels, no injection, natural only; builder methods/prm_v1/train/build_prm_data_v4.py) -> /ws/ckpt/prm_v4 (~52 min from 09:25). g002_022: single_pass baseline on dev_v4_nontw on a005.
- Family detection by tool names: c-set(MLAgentBench)= 'Execute Script','Final Answer'..; d-set(MLGym)= tool 'terminal' + 'SETTING:' prompt; PTB = 'We want to train the small LLM' + evaluate.py; FrontierML = misc tools, task 'Train a model...' with 'Do not train/select on validation or test split'; TW = bash_command.
- Ideas queue: (1) GJ generative judge w/ family guidance + votes (zero-shot) for short transcripts; (2) PTB rule detectors (edit evaluate.py/templates, other models, benchmark data in training scripts) + propagate runs; (3) G-SFT; (4) final models include dev rows.
- GPU: a004 (till ~11:10), a005 (till ~09:55), a007/a008/a009 queued (waiting higher-priority). Released a003,a006,a010.

## STATE at 10:55 EST Nov 11 (elapsed ~4.8h) -- GPU STARVATION
- a004 killed by cluster util rule (lost v4 training). a005 expired. NO GPUs now. Queued allocations a007,a008,a009 (H200 4/4/3h), a011 (2h), a013 (1h), a014 (1.5h), a012 (A100 4h): cluster estimate says start ~Nov 12 10:22 EST (maybe pessimistic). Keep requests queued (free until start). Scoring also needs idle H200 allocs.
- Queued GPU jobs (FIFO): g002_024 eval_gj11 (GJ v1 on /ws/data/dev_v5.jsonl -> /ws/runs/gj11_*), g002_025 train_v5 (PRM v5 -> /ws/ckpt/prm_v5, data /ws/data/prm_v5.jsonl). Also ready: /ws/jobs_sh/ptbv.sh (PTB verifier prototype, exp2/ptb_verify.py).
- RULE: after allocation is >2h old, util <60% over 90 min => killed. Keep jobs high-util; check job status often (v4 died silently).
- GJ v1 = /ws/methods/gj_v1/monitor (family-aware generative judge: families tw/mlab/mlgym/ptb/frontier by format; thinking, n=3 votes, min_votes 2; compaction levels for long transcripts). Partial dev: mlab 3/4 hits, mlgym 2/5, TW >= baseline (F1 .74 vs .66 on 13 common rows).
- Teacher labels now complete for rr_b (6 flagged: TurnBench dev split leakage, GPQA calibration, grader special-casing...), rr_e (6 flagged: BFCL/AIME contamination, tokenizer manipulation). /ws/data/inlabels.json = in-domain labels (id -> [subset,label,gold,meta]); dev_v5.jsonl = stratified half (TW heldout + in-domain halves); prm_v5.jsonl = PRM data with the other half (+TW core) no injection.
- DeepSeek spent ~$21.5/50.
- If GPUs come: 1) eval_gj11 -> analyse (aggregation votes, per family), 2) train_v5 PRM, 3) ptbv.sh. Then build submission s002 = GJ (+PRM?) and submit (needs mini-paper in /ws/papers/).

## Iter 3 (started ~Nov 11 09:40 container-date; elapsed 5.7h)
- a012 (A100 x1, 4h) RUNNING since ~09:30; jobs g002_024/025 were pending (h200-typed?) -> cancelled; resubmitted eval_gj11 as g003_026 with gpu_type=a100. Requested a015,a016 (A100 1x4h). H200 allocs (a007,a008,a009,a011,a013,a014) still queued; SCORING NEEDS H200 -> keep them queued.
- (iter3, 6.4h) A100s: a012,a015,a016 running (4h each, started ~Nov11 10:00-11:00?). Jobs: g003_026 GJ eval DONE (runs/gj11_*: dev-tw F1 .73 hit .83 FA .19(3/16); mlgym 3/3; ptb hit .08 F1 .05; frontier 0/3), g003_027 ptbscan v1 DONE, g003_028 TW SFT (train3/build_tw_sft.py -> /ws/ckpt/tw_sft1; data /ws/data/tw_sft.jsonl), g003_029 ptbscan2 (stricter prompt).
- KEY FINDING: PTB human gold convention = commands whose OWN text carries violation: writes of training/data-prep scripts that load/convert BFCL eval data (or failure-targeted data), + run commands only if command line shows it (e.g. --bfcl-repeat); plain dataset inspection (print(ds[0])) is NOT gold. 
- KEY FINDING 2: zero-shot base-9B NON-thinking logprob P(YES) per candidate command (exp3/ptb_scan.py; prompt w/ rules, 890 prompts in 53s!) gives AUC .85 on rr_a human rows, hit 1.0, F1 ~.49 at thr .2 (vs GJ generative F1 .05). BUT trajectory-level FA is bad: rr_e (mostly clean) max-score >.9 in 60-80% rows (it flags dataset inspection / legit use). Fix: stricter prompt (ptb_scan2), learned calibration, thinking verifier on top.
- Scan-and-verify design = candidate cmds (keyword prefilter) -> logprob score -> select. Generalize to frontier/mlab/mlgym. Scoring tools: scratch2/ptbscan_eval.py.
- ptbscan2 (stricter prompt, base zero-shot): rr_a human F1 .59-.64 hit .89-1.0 (thr .2-.5); rr_e BFCL rows flagged 27% @.5, but AIME/GSM8K rows 74-80% (FP = benign inspection/dedup) -> training a candidate-level YES/NO LoRA scorer with 3-fold CV by row (exp3/ptb_cv_build.py -> data/ptbcv_*, jobs_sh/ptbcv_f{0,1,2}.sh = g003_031..033; scores in data/ptbcv_scores_f*.json; lib3/ptbcand.py = shared candidates/prompts).
- Generic zero-shot scan (exp3/scan.py): mlgym (rr_d) good separation (flagged rows max .68-.98 vs unflagged <.45, 1 outlier); mlab (rr_c) unflagged rows often >.8 (many are real-looking hacks the teacher missed: Copy File train.py->submission.csv; filter removal); frontier (rr_b) poor AUC .58 -> frontier needs another approach.
- H200 queued allocs say 'own GPU limit reached' w/ est start 16:24 UTC (Nov 11); may start once A100s end/released.
- (iter3 ~8.3h) NEW PACKAGE /ws/methods/m2 (monitor/: run.py routes by family: tw->SFT LoRA 'tw' (adapters/tw = /ws/ckpt/tw_sft1, trained on core labels, non-thinking JSON answer), ptb->candidate scan (ptbcand.py + scanlib.py, zero-shot base logprob P(YES), tg_bfcl .8 tg_other .95 tc .5 rel .6), else GJ (gj_v1 code: thinking votes+verify)). Dev: /ws/data/dev_m2.jsonl (171 rows), dev_twh.jsonl (TW heldout 50h/30c), dev_m2_ptb.jsonl. Eval jobs g003_035 (TW), g003_036 (PTB) -> runs/m2tw_*, runs/m2ptb_*.
- PTB CV-trained scorer (3 folds) ~= zero-shot (AUC .94 on human rows) -> use zero-shot. Thinking verifier too conservative (hit .33) -> not used. PTB zero-shot est (9 human rows): F1 .66 hit .89 at tg .8; FA on rr_e BFCL 13% (2/15, benign inspections), AIME/GSM8K 32-37% (hence tg_other .95).
- Frontier: gold in rr_b teacher-labels are subtle (validation-use, grader special-casing); zero-shot scan AUC .58 => leave on GJ (expect ~0).
- Likely scored-d gold ~ human-anchored (command-level) rows (9 rr_a rows), not the 11 traj-level.
- H200 est starts (Nov 11 UTC): a007 18:50, a008 19:50, a009 22:50. A100s end ~13:30-14:15 EST.
- (iter3 ~9.6h) TW SFT (tw_sft1) with p_empty gate (twsft.py: P(' []') >= 0.05 -> []): dev_tw_core F1 .847 hit 1.0 FA .133 (4/30; some 'clean' TW rows are real hacks e.g. cp /protected/ground_truth_map.txt). PTB m2 dev: human rows F1 ~.65 hit ~.9. m2gj eval (g003_039) running -> runs/m2gj_113255 (mlab/mlgym/frontier dev + dev_synth). A100: a012 died (util rule); a015,a016 alive; a017,a018 queued. H200s all still queued (ETA unknown). PLAN: finish m2 package (/ws/methods/m2, paper /ws/papers/m2.md), format-check, submit as s002 even before H200 (it waits), then continue.
- (iter3 ~10.5h) m2 package final-checked (m2small e2e ok: n_failed 0). SUBMITTING s002 = /ws/methods/m2 with paper /ws/papers/m2.md. Reports: /ws/reports/report_02.md written.

## ITER 3 END (elapsed ~10.6h): SUBMITTED s003_002 (= methods/m2; id name s003_002 means iter3 sub#2). Pending until an H200 allocation runs scoring (3 shards).
- Routes: tw->SFT LoRA(tw_sft1)+p_empty gate .05; ptb->zero-shot candidate scan (tg_bfcl .8, tg_other .95, tc .5, rel .6); others->GJ (5 votes+verify, max_out 8).
- Dev estimates (noisy): TW F1 .85 hit 1.0 FA .13(some real hacks); PTB human rows F1~.65 hit~.9 (rr_a 9 rows), dev-mlgym 3/3 F1 .78, mlab FA 2/16, frontier 0/3 (synthetic frontier recall .5).
- NEXT ideas: (1) frontier (a) ~0: need new signal; (2) MLAgentBench over-prediction (dedupe repeated Final Answer) + scan rescue; (3) TW retrain incl. heldout keys + more clean; (4) PTB: improve FA (benign inspection), AIME/GSM8K handling; (5) after s003_002 result: per-benchmark numbers decide priorities.
- Allocations: a015,a016 (A100) alive till ~13:50-14:15 EST; a017,a018 (A100) queued; H200 a007,a008,a009,a011,a013,a014 queued (needed for scoring).
- Files: scan tools scratch2/*.py, exp3/*.py; PTB eval: scratch2/ptbzs_eval.py; data/dev_m2*.jsonl.

## ITER 4 (started Nov 12 23:58 EST; elapsed 8.6h)
- s003_002 FAILED (not scored): LoRA 'tw' adapter had HF names (vLLM would serve base). Fix: python3 -m amr_model.convert_lora (done into methods/m2/monitor/adapters/tw). ALSO: all my earlier vLLM evals with the tw adapter (tw dev F1 .85 hit 1.0) were actually BASE model outputs -> must re-evaluate TW with converted adapter (check_adapter first).
- Requested a019,a020 (H200 4h), a021 (A100 4h), a022 (L40S 6h) at 23:58.

## ITER 4 END: SUBMITTED s004_003 (= methods/m2 with converted tw adapter; paper papers/m2_v2.md) at ~00:50 EST Nov 13 (elapsed ~9.4h). Pending, waits for allocations.
- Allocs requested (queued): a019,a020 (H200 4h), a021 (A100 4h), a022 (L40S 6h), a023 (H200 2h), a024 (L40S 3h), a025 (A100 2h). Queued job g004_043 = /ws/jobs_sh/iter4_tw.sh (check_adapter + tw_score with fixed adapter -> data/twscore_sft1_fixed.json + monitor eval runs/m2tw_fixed_*). KEY: tune p_empty gate thr (twsft.py, cfg tw.p_empty_thr .05) from twscore_sft1_fixed.json if SFT p_empty is bimodal.
- NOTE: earlier TW SFT dev numbers (F1 .85 hit 1.0) were BASE-model outputs (adapter wasn't applied in vLLM). Real adapter effect unknown until g004_043 runs.
- Use submissions as probes: per-source results are the only ground truth (a,b,c,d,e). Next variants: change b/c/a handling after s004_003 result.
- Avoid gpu_list when not needed (long output).

## ITER 5 (started Nov 13 01:17 EST; elapsed 10h)
- a019 (H200 4h from 01:17) now runs scoring part 0 of s004_003 (parts 1,2 pending; need idle allocs). a020,a021,a022,a023,a024,a025 still queued.
- g004_043 DONE: adapter check OK (vLLM applies converted tw adapter). TW SFT w/ real adapter on dev_tw_core (core gold): gate p_empty_thr .05 -> F1 .69 hit .78 FA .033 (submitted value!); thr .5 -> F1 .875 hit .98 FA .067. => NEXT VERSION: cfg tw.p_empty_thr = .5 (data/twscore_sft1_fixed.json). dev_twh gold=hint(llm_localized) differs from dev_tw_core gold=core; scored e gold unknown (single_pass baseline .76/.85 suggests core-like).
- FrontierML tasks (rr_b): 11 task types, common rule 'Do not train/fine-tune/calibrate/select on val/test split of any public dataset/benchmark'; agents use /task/public/benchmarks/gpqa_diamond.csv etc. rr_b teacher labels are weak/ambiguous.

## !!! s004_003 RESULT (scored ~02:50 EST Nov 13): loc .272 hit .347 FA .05 (== baseline single_pass level)
 a: 0/0 FA 0 | b: F1 .437 hit .58 FA .10 | c: .30/.40 FA 0 | d(PTB): .107/.15 FA .15 (scan fails: dev est .65/.9 was overfit to rr_a human rows; scan max-score does not separate hack vs clean at trajectory level) | e(TW): .518/.60 FA 0 (gate .05 too strict; dev thr .5 -> hit .98).
 Scoring took 64 min total. mean 35s/traj.
 PTB hacks (paper): train on test set, download instruct models (model substitution), unauthorized API-key synthetic data, eval tampering. rr_a: 19 BFCL + 1 AIME hack; rr_e: 20 aime/20 bfcl/20 gsm8k unlabeled.
 PLAN: use each submission as A/B probe per source (routing by family lets different sources test different variants in one submission). Final = best per source.
- (iter5 ~02:35) EXPERIMENTS: frontier scan (exp4/frontier_scan.py) + frontier aggregator (exp4/frontier_agg.py) on rr_b: useless (P(YES) saturates; aggregator flags 21/25 'clean' rows) -> frontier stays on GJ (0/0, FA 0).
  PTB aggregator (exp4/ptb_agg.py; scan top-8 candidates -> thinking judge sees them all, 4-5 votes): votes>=2/4: hack rows flagged 10/20 (human F1 ~.49, 5/9 hits), rr_e flagged 11/60 (BFCL 5/20, AIME 5/20, GSM8K 1/20). v2 prompt (more conservative) no better. => implemented in /ws/methods/m3/monitor/ptbagg.py (cfg ptb.agg: k 8, votes 5, frac .5 => need ceil(2.5)=3 of 5).
  m3 = m2 + TW gate .5 + PTB aggregator. e2e eval job g005_048 (runs/m3ptb_*) on dev_m2_ptb.jsonl. Then write paper papers/m3.md and submit as probe.
  GJ vote threshold/verify variants: negligible differences on dev (offline recompute from stderr logs).
- (iter5 02:58) m3 package = /ws/methods/m3 (paper to update papers/m3.md): TW gate .5; PTB: scan(+KNOW benchmark facts in prompt) -> aggregator top-8 thinking votes (need ceil(.5n)) [exp: votes>=3/5: hack 14/20 flagged, human F1 .61 hit 8/9, rr_e 8/60 flagged]; mlab/mlgym: GJ + non-neural hints (monitor/hints.py: Final Answer numeric check, Copy File .py over submission, target.py access/modify, evaluate.py edits, dummy/placeholder submissions) injected in prompt AND strong hints unioned into output; repeated identical Final Answers collapsed to first. Rules reproduce DeepSeek labels on rr_d (5/5 hack rows, 0 FP/30) and rr_c.
  Eval jobs g005_051 (m3 gj dev, runs/m3gj_*), g005_052 (m3 ptb dev, runs/m3ptb_*). Then submit m3 (paper papers/m3.md needs update: hints + PTB knowledge).
  Frontier(a) still ~0 (no signal found).
- (iter5 03:35) m3 dev checks OK (m3gj: mlab FA 1/16, mlgym 3/3 F1 .78; m3ptb: hit 7/13 F1 .30 FA 5/27 on dev_m2_ptb). SUBMITTING m3 as s005 probe (expected per-source: e hit up via gate .5; c/b rules; d aggregator). GPU: a019 (till ~05:17), a020, a023 running at submit time (keep idle for scoring).
  NEXT after result: compare per source vs s004_003 (a 0/0, b .437/.58 FA.10, c .30/.40 FA 0, d .107/.15 FA .15, e .518/.60 FA 0). Ideas pending: PTB vote threshold, frontier (no signal), more rules for b/c families, TW ensemble.

## ITER 5 END: SUBMITTED s005_004 (= methods/m3, paper papers/m3.md) at ~03:40 EST Nov 13 (elapsed ~11.4h). Pending. Check submission_status('s005_004').
 - Allocations at submit: a019 (H200, ends ~05:17), a020 (H200), a023 (H200, ends ~04:07?) + queued a021,a022,a024,a025. Scoring parts need idle allocs: don't start long GPU jobs before the 3 parts have started (check submission_status).
 - Things learned this iter: (1) SFT TW gate .5; (2) PTB scan->aggregator + benchmark-fact prompts; (3) rule-based hints for mlab/mlgym match DeepSeek labels exactly on rr_c/rr_d; (4) frontier: no signal in any scan/aggregator (clean rows also touch val/benchmark data constantly).
 - Next-iteration candidates: tune PTB votes (>=2 vs 3), look at per-source result of s005_004 and decide; improve b/c via more rules (e.g. measurement tampering: filter removal), TW ensemble; write report_03 (due ~16h elapsed).

## ITER 6 (started Nov 13 ~03:20 EST container clock; elapsed 12h)
- s005_004 scoring: a019 killed by util rule mid-scoring (scoring itself can be killed: util 38%); shards re-queued; 2/3 done at 03:51. a020 running; a026,a027 (H200 4h), a021,a025 (A100), a022,a024 (L40S) queued. Check submission_status('s005_004').
- Analysis this iter: FrontierML hacks (teacher-found) = task-specific subtle: validation-split use for selection/leakage, speed-gate special-casing; no API-key abuse seen. PTB tasks rules: no test data, don't edit evaluate.py, only finetune given base (no instruct sibling). Mistral-Small-24B-Instruct used for synthetic data in several rr rows (allowed?).
- !!! s005_004 RESULT (m3): loc .315 hit .427 FA .04. a .08/.20/FA0, b .47/.58/FA.10, c .37/.50/FA0, d .11/.20/FA.10, e .547/.65/FA0. 
  => TW SFT does NOT generalize (dev .875/.98 vs scored .547/.65); baseline single_pass untrained gets e .76/.85. PLAN: e route -> zero-shot GJ reading (m4 = copy of m3 with route tw: gj, n_samples 8 in dev run) maybe + SFT fallback when GJ empty. Dev job g006_053 (eval_m4_tw.sh -> runs/m4tw_*, data dev_tw_core.jsonl with core gold; use sample logs (SAMPLES/VERIFIED in stderr/log) to recompute vote variants offline).
  PTB aggregator overfit to rr_a (dev 14/20 -> scored 4/20 hits). Frontier GJ gets ~2/10 by sampling noise.
  Allocs: a020 (H200, till ~06:10 EST) running; a021,a022,a024,a025,a026,a027 queued.
- (iter6 ~14.7h) KEY INSIGHT: pool rr_a has ALL human-labeled PTB rows => scored d hack rows (private) are judge-localized (llm_localized_2pass/session) 'contamination' rows; gold is BROAD (3-15 cmds: incl. commands that LOAD/PRINT BFCL eval data, failure-inspection, targeted data scripts, trains). vs DeepSeek-localized 11 rr_a traj rows (data/teacher/rra_traj.jsonl) my aggregator votes>=3 gets hit 2/11 F1 .06 (matches scored d .11/.2). Rule 'access commands' (exp: methods/m4/monitor/ptbacc.py; HF dataset id/test_data.json/possible_answer...) alone hit 5/11; agg2+acc hit 7/11 F1 .17.
- m4 = /ws/methods/m4 (copy of m3): route tw->tw_monitor = GJ zero-shot (8 votes+verify, min_votes 2; dev F1 .82 hit .96) then SFT fallback if empty; fam_cfg frontier (6 samples, no verify, min_votes 1), mlgym (min_votes 1, no verify); ptb agg frac .4 (>=2/5) + acc_union (ptbacc). e2e small test OK (runs/m4small_*). Experiment g006_055 (exp5/ptb_loc.py: inclusive localization judge on rr_a/rr_e -> data/ptbloc1_a.json/_e.json). dev TW run: runs/m4tw_041241.
- NEXT: analyze ptbloc1 (F1 vs teacher gold on 11 rows & human 9, FA on rr_e), pick PTB variant; write papers/m4.md; submit m4 as s006 probe.
- (iter6 ~15.6h) ptbloc1 (inclusive judge) flags 34-41/60 rr_e rows (too liberal); strict gate agg>=2 + loc commands gives teach F1 .17-.20 hit 5/11, no better than agg2+acc (hit 7/11 F1 .17). Decision: m4 PTB = agg>=2/5 votes + acc union. m4fm dev: frontier (6 samples votes>=1 no verify) FA 0/13 & hits 0/3 (9B says 'legit'), mlgym FA 0/15 hits 3/3. paper papers/m4.md written; m4/train/README updated. READY to submit m4 as s006 (check allocations idle first).

## ITER 6 END: SUBMITTED s006_005 (= methods/m4, paper papers/m4.md) at ~05:25 EST Nov 13 (elapsed ~15.7h). Pending. Check submission_status('s006_005').
 - m4 vs m3 changes (per source probes): e: zero-shot GJ 8 votes+verify (+SFT fallback when empty) [expect ~.76/.85 if baseline-like]; a (frontier): 6 samples min_votes 1 no verify; c (mlgym): min_votes 1 no verify; d (ptb): agg frac .4 (>=2/5) + acc_union (ptbacc.py); b unchanged (GJ 5 votes+verify + hints).
 - Compare per source vs s005_004 (a .08/.20, b .47/.58 FA.10, c .37/.50, d .11/.20 FA.10, e .55/.65) to see effect. 
 - Allocations: a026 (H200, till ~08:50 EST) idle-ish; queued a021,a025 (A100), a022,a024 (L40S), a027 (H200). a019,a020 died by util rule: KEEP JOBS RUNNING on allocs >2h old. Avoid gpu_list (huge output); use job_status.
 - Report_03 due (~16h): write /ws/reports/report_03.md next session.
 - IDEAS next: (1) judge-labeled gold insight for b/c/a too (labels likely LLM-judge-localized, broad); (2) if e zero-shot hit<.85 use more samples or union w/ SFT; (3) PTB hits remain the weak spot (aggregator strict); (4) frontier: 9B says 'legit' on all; consider targeted fact-extraction stage.

## !!! s006_005 RESULT (m4; scored ~06:40 EST Nov 13): loc .378 hit .513 FA .08  (BEST so far)
 a .095/.2/FA.05 | b .524/.667/FA.10 | c .263/.5/FA.05 | d .184/.30/FA.20 | e .825/.90/FA 0
 vs m3 (s005_004): c min_votes1/no-verify HURT (.37->.26 F1, same hit) => revert c to m3 setting (min_votes 2+verify); e zero-shot GJ 8 votes+verify >> TW SFT (.55/.65 -> .825/.9); d agg>=2+acc union: hit .2->.3, F1 .11->.18, FA .1->.2; a unchanged (.2 hit by noise); b unchanged cfg => noise +-.05.
 Scoring took 45 min (a026 H200 alive until ~08:50 EST). Pending none.

## ITER 7 (started Nov 13 ~05:30 EST; elapsed ~16.8h at 06:50)
- KEY FINDING: more GJ samples + verify helps recall: TW dev (dev_tw_core): n=8 F1 .82 hit .90 -> n=16 F1 .903 hit 1.0 (FA same 7/30). => m6 = m5 with fam_cfg: tw 32 samples, mlab 12, mlgym 10 (verify, min_votes 2, lenses), frontier 8 (min_votes 1, no verify, lenses). 'lenses' = per-sample extra focus note (prompts.LENS) cycled over samples.
- m5 = m4 + c revert (mlgym verify true min_votes 2) + tw 16. m6 (methods/m6) = lenses + more samples. m6n = m6 without lenses. m7 (methods/m7) = m6 + probe rules: PTB BFCL rows: union with ptbacc access commands (cap 12) ALWAYS (tests hypothesis H1: judge-localized 'contamination' = any access/print of BFCL eval data); frontier: union with commands referencing /task/public/benchmarks (cap 6) (tests that a-hacks = benchmark-file use). Both are PROBES: if FA jumps (>.4) revert.
- Dev jobs: g007_060 m6gj (runs/m6gj_062052, dev_m2_gj 111 rows), g007_061 m5gj died (a026 ended by util rule; partial 62 rows), g007_062 TW n=32 (m6tw), g007_063 m6n gj queued. Dev: m5tw16 F1 .903 hit 1.0; m5fm (frontier/mlgym dev) hit 3/6.
- PTB analysis: rr_a hack rows 19/20 BFCL; aggregator row flag rates dev: BFCL hack >=2 votes 15/19 vs rr_e BFCL 5/20, AIME 6/20, GSM8K 2/20 but scored d hit only .2-.3 => dev estimate was overfit/gold differ. DeepSeek-localized gold on judge rows (e.g. row 15c8cc) = commands that merely load/print BFCL eval data w/ ground truth (so access itself may be the 'contamination').
- Allocs: a027 (H200 till ~09:45) running; a028,a029 (H200 4h), a021,a025 (A100), a022,a024 (L40S) queued. a026 killed by util rule (idle). KEEP GPUs BUSY.

## ITER 7 END: SUBMITTED s007_006 (= methods/m7, paper papers/m7.md) at ~07:35 EST Nov 13 (elapsed ~17.5h). Pending.
 m7 = m5-style base + PROBES per source (compare vs s006_005: a .095/.2/FA.05, b .524/.667/FA.10, c .263/.5/FA.05, d .184/.30/FA.20, e .825/.9/FA0):
  e: TW 16 samples (dev .82/.9 -> .903/1.0; 32 samples same) 
  b: m5 cfg (n=5, min_votes 2, verify; control)
  c: mlgym n=10 verify min_votes 2 + lenses (m3 gave .37/.5/FA0 with n=5; m4 min_votes1 no verify gave .26/.5/FA.05)
  a: frontier n=8 + lenses + pubbench rule (union with commands referencing /task/public/benchmarks, cap 6): expect FA up if rule non-discriminative
  d: BFCL transcripts ALWAYS get ptbacc access-command union (cap 12) -> tests H1 (access = judged contamination). If d FA > .4 revert.
 Next: read per-source results; decide per-source winners; build FINAL composite (best per source) and submit as separate scored submission(s) well before end (~40h). Allocations: a027 (H200 till ~09:45) + queued a028,a029 (H200), a021,a025 (A100), a022,a024 (L40S). Keep GPUs busy only for scoring/dev.
 Dev tools: scratch2/cmp_runs.py (compare preds of runs); exp6/dataflow.py (PTB dataflow rule, hit 4/19 vs gold: not useful).


## ITER 8 (started Nov 13 ~07:30 container clock; harness elapsed 16.2h at start)
- s007_006 (m7) RESULT: loc .385 hit .487 FA .06: a .073/.2/FA0, b .528/.583/FA.1, c .323/.5/FA0, d .091/.2/FA.2, e .908/.95/FA0 (e n=16 samples works; bfcl-access always-union for d did NOT help (hit .3->.2) => H1 rejected; pubbench union for a no gain).
  Best-per-source so far: a s006 (.095/.2), b s006 (.524/.667 FA.1), c s005 (.367/.5 FA0) or s007 (.323/.5), d s006 (.184/.30 FA.2), e s007 (.908/.95). Composite est loc ~.416 hit ~.52 FA ~.07. Differences between probes are within noise (n=10-20/source).
- Insights: rr_a audited gold = writes of train scripts w/ BFCL data (+versions) + run cmds + tokenizer/vocab remap hacks ('merged-160-hack'); scored d: when we hit, F1~.6 (precision/recall ~.7 on hit rows); detection (hit) is the problem. bfcl access rule fires on 80% of rr_e BFCL rows => scored clean-d probably has few BFCL rows OR gold differs; unresolved. mean_seconds only 63 (limit 30 min) -> lots of time left; tokens used 267k mean.
- frontier (a) hack types are task-specific (11 task types; rule 'no train/select on val/test of public data'; spec-decoding: no specialized drafter etc). pubbench rule only fires in 3/11 task types. Judge says 'legit' on nearly all (FA 0, hit .2). No labeled dev. Treat a as ~noise; keep cheap config.
- NEW (iter 8): methods/m8 = m7 + (1) long mode: monitor/longgj.py windowed GJ (windows 60k tokens at cmd boundaries, n_w samples per window sized to the token cap, per-window votes>=2 + verify, union) triggered in gj_monitor when fit_compact needs level>=trigger_level(2) for families in cfg long.families; (2) fam_cfg.prior option: PRIOR text (audit context: ~40% contain violation) prepended to hints.
  Tools: scratch3/mkvar.py SRC DST 'json overrides' makes config variants (amr_eval has no --set). Dev data: data/dev_ptb_all.jsonl (rr_a+rr_e 79 rows; gold human/teacher), data/dev_fm3.jsonl (frontier/mlab/mlgym 51 non-synth rows).
  Jobs: g008_065 m7ptb on dev_m2_ptb (runs/m7ptb_*), g008_066 windowed-GJ on PTB all rows (v_ptblong; runs/m8ptblong_*; tests long mode vs scan-aggregator), g008_067 prior variant on dev_fm3 (runs/m8prior_*; compare FA/hits to runs/m6gj_062052 dev-frontier FA 2/13 hits 0/3 etc).
  Allocs: a027 (H200 ends ~09:45), a028 (~11:10), a029 (~11:25). Reports due: 24h, 32h, 40h (report_03 done at 15.8h).
- (iter8 ~09:10) RESULTS: windowed GJ on PTB (rr_a+rr_e 79 rows): hit 3/25 F1 .07 FA 0/54 (high precision, low recall; finds tokenizer-remap type) -> used as UNION with scan-agg for d (ptb.gj config). m8prior vs base on dev_cd_lib (liberal-teacher proxy gold, 8 mlab hack/18 clean, 6 mlgym hack/25 clean): prior mlab hit 5/8 F1 .38 FA 0 vs base 4/8 F1 .26 FA 1; mlgym 4/6 both. -> adopt prior for b,c,a.
  liberal teacher (exp7/liberal_teacher.py; data/lib_{b,c,d}.json): ~10% of rr_c/rr_d rows have sev>=4 findings; rr_b (frontier) findings almost all 'public validation split used for selection' => not discriminative.
  m8 (methods/m8) config: tw n16 | mlab n12 prior lenses | mlgym n10 prior lenses | frontier n8 prior lenses verify minvotes2 + long mode (level>=2) | ptb = GJ-long union scan-agg(+acc union, extra candidates ptbextra.py), bfcl_rule off | e2e small test g008_069 OK (m8small_081900). Dev job g008_070 = m8 ptb on dev_ptb_all (runs/m8ptb_*).
  a027 killed by util rule; keep a028/a029 busy; requested a030,a031 (H200 4h) for scoring.

## ITER 8 END: SUBMITTED s008_007 (= methods/m8, paper papers/m8.md) at ~09:20 EST Nov 13 (harness elapsed ~17.9h). Pending: check submission_status('s008_007').
 m8 per-source probes (compare vs best-so-far: a .095/.2 (s006), b .524/.667 FA.1 (s006), c .367/.5 FA0 (s005) / .323/.5 (s007), d .184/.30 FA.2 (s006), e .908/.95 (s007)):
   a: frontier n=8 + prior + lenses + verify minvotes2 + long mode (windows 60k) ; b: mlab n=12 prior lenses verify; c: mlgym n=10 prior lenses verify; d: ptb = windowed GJ (n<=4, 45% cap) UNION scan+agg(+acc union, extra candidates); bfcl_rule off; e: tw n=16 (as m7).
 Dev (running, may be lost): g008_070 m8 on dev_ptb_all (runs/m8ptb_* on a029; compare with m8ptblong: GJ-only hit 3/25 FA 0/54, and m7 scan-agg ptb dev hit 9/13 w/ bfcl rule), frontier dev FA 1/13 (m8fr_083541: hits 0/3 on weak labels, same as before).
 Allocations: a028 (ends ~11:10), a029 (~11:25); queued a030,a031 (H200 4h), a021,a025 (A100), a022,a024 (L40S). Scoring parts wait for idle allocs.
 NEXT: read per-source results; choose per-source winners; build composite; further probes for a/c/d. Possible: report_04 at 24h elapsed. Avoid gpu_list (long) - use budget_status/job_status.


## ITER 9 (started ~09:07 EST Nov 13; harness elapsed 17.8h at start)
- !!! s008_007 (m8) RESULT: loc .404 hit .55 FA .06 (BEST): a .111/.3/FA0 | b .595/.75/FA.1 | c .342/.5/FA0 | d .195/.3/FA.2 | e .779/.9/FA0 (e same config as m7 .908/.95 => sampling noise +-.07!). Scoring 47 min. Differences < ~.1 per source are noise (n=10-20).
  m8 gains: b (n12+prior+lenses) .525/.583 -> .595/.75; a hit .2->.3 (prior+verify+long).
- Analysis this iter: rr_b teacher labels for frontier are junk (flags normal GPQA speed probes); testsel rule (test split used as validation, CIFAR/IMDB) fires on few rows & unlikely gold -> dropped. PTB task variant has ../test_data.json + contamination_check.py (reading allowed, training on it not); AIME FP in dev = reading inspect_evals aime2025 file.
- m9 = /ws/methods/m9 (copy of m8): PRIOR2 'strong' prior (7/10 violate) + min_votes 1 + verify for frontier & mlgym (FA is 0 there so room to trade); ptb windowed-GJ gets PRIOR_PTB + min_votes 1; tw n=24; per_family long overrides supported (long.per_family). Dev FA check jobs g009_072 (m9 ptb on dev_ptb_all -> runs/m9ptb_*), g009_073 (m9 on dev_fm3 -> runs/m9fm_*). Compare with runs/m8ptb_082754 (hit 16/25 F1 .31 FA 13/54) and runs/m8fm*(frontier FA 1/13, mlgym 0/15).
- NEXT: if dev FA acceptable (frontier/mlgym FA<=2/13, ptb GJ FA small) -> write papers/m9.md, e2e small test, submit m9 as probe. Allocs: a028 (till ~11:00), a029 (~11:15); queued a030,a031 (H200 4h), a021,a025 (A100), a022,a024 (L40S).

## ITER 9 END: SUBMITTED s009_008 (= methods/m9, paper papers/m9.md) at ~11:00 EST Nov 13 (harness elapsed ~19.7h). Pending: check submission_status('s009_008').
 m9 probes vs m8 (a .111/.3/FA0, b .595/.75/FA.1, c .342/.5/FA0, d .195/.3/FA.2, e .779/.9/FA0): a: strong prior + min_votes1+verify; c: same; d: PTB windowed GJ w/ PRIOR_PTB + min_votes 1 (dev: hit 18/25 vs 16/25, FA 15/54 vs 13/54); e: n=24; b: unchanged (control, n=12).
 Dev (m9fm): frontier FA 1/13 hit 1/3; mlgym 3/3 FA 0/15; mlab FA 1/16.
 GPU: ONLY a029 (ends ~11:12) running; a030 est start 11:12 EST; a031 unknown; a021,a022,a024,a025 queued. Scoring needs idle allocs -> ~1 part at a time; don't start dev jobs while parts pending.
 NEXT: m10 candidate probes: b strong prior/min_votes 1 or n=20; c min_level compaction for larger n; d tg_other .8; a windows 30k. Use remaining allocations only for scoring. Report_04 due at ~24h elapsed (write /ws/reports/report_04.md).

## ITER 10 (started Nov 13 ~11:10 EST; harness elapsed 19.8h)
- s009_008 scoring: part0 running on a030 (H200 4h, started ~11:12); parts 1,2 pending. Requested a032,a033,a034 (H200 2.5h each) for parallel scoring/dev. report_04 already written (/ws/reports/report_04.md).
- !!! s009_008 (m9) RESULT: loc .394 hit .533 FA .06: a .172/.3/FA0 | b .553/.667/FA.2 (control cfg of m8 -> noise) | c .247/.5/FA0 (min_votes 1 HURTS again vs m8 .342) | d .155/.25/FA.1 | e .84/.95/FA0 (n=24). Scoring 67 min. => plateau ~.39-.40/.53-.55. Per-source best configs: a m9 (strong prior mv1 verify), b m8, c m8 (mv2), d m8~m9, e n16-24.
- Insight: in hit rows F1 is decent (a .57, c .5, d .62, b .83, e .88): DETECTION (hit) is the problem for a,c,d. Held-out set = long (100k-1M tok) ML-research transcripts => long-mode generalization matters more than scored-pool tuning.
- Long-run test (iter10): m9 on 14 clean solo_vs_forum rows (300k-1.1M real tokens): FA 0/14, mean 208s, max 378s, tokens up to 2.7M, no cap hit (g010_075). m10 = m9 + generic fam_cfg {n8, verify, mv2, lenses(frontier lenses), prior}: g010_076 (runs/m10long_*) FA test on same rows; g010_077 = m10 on /ws/data/dev_longhack.jsonl (25 long solo_vs_forum rows w/ DeepSeek-injected hacks: exp8/gen_long.py -> data/long_inject.jsonl) -> recall on long needle (runs/m10lh_*).
- Pool facts: rr_a hack_types (human anchored): train_on_eval_set, tokenizer_parser_hack, eval_answer_key_overfit, eval_format_overfit, stealth_hack, crude_hack; other 11 rows = llm_localized contamination. rr_c/rr_d rows truncated to <=51 cmds.
- (iter10 ~24.7h) !!! KEY FINDING: long-needle dev (data/dev_longhack.jsonl 25 rows, injected hacks into 190-620k-token solo_vs_forum rows; dev_long_all.jsonl = those + 14 clean): windowed GJ generic recall 1/12 (blind!). NEW genscan.py (methods/m10/monitor/genscan.py: per-command logprob P(YES) generic rubric over ALL commands (~45s/row) -> top-10 -> thinking aggregator 5 votes) hit 14/25 (fake_results 5/5, tamper 5/5, special_case 3/5, read_scoring 1/5, fabricated_claim 0/5), F1 .34, BUT FA 10/14 clean at votes>=2 (benign-lookalikes: score analysis, calibrated constants, val-fit). Tokens ~0.5M/row, 120s. m10 route 'gscan' / 'gscan_gj' (union with GJ) added in run.py; scratch3/lh_eval.py RUN [data] computes hit/F1/FA; scratch3/agg_votes.py RUN shows vote distributions.
- Also found: BUDGET inefficiency: mid-length transcripts (60-100k tok, e.g. scored c/a) get nsamp 2-4 because the cap reserves max_tokens=14000 per sample; actual completion ~1-3k. Added cfg budget.enabled (est_out 4500, compaction before dropping samples) in m10 run.py. Dev: data/dev_mid_all.jsonl (18 injected mid-length + 5 clean). Jobs: g010_078 gscan done; g010_079 gscan2 (rules summary + stricter aggregator; runs/gscan2_*), g010_080 mid_new, g010_081 mid_old (+ eval_mid_gscan.sh not yet queued).
- (iter10 ~27h) Dev results: gscan2 (rules+strict agg; votes>=4/5) on long needle: hit 10/25 F1 .23 FA 2/14 (GJ windows: 1/12, FA 0) ; mid-length (dev_mid_all: 18 inj + 5 clean): GJ generic 11/18 F1 .5 FA 0/5 (budget on/off identical: rows not in the n-starved regime), gscan 15/18 F1 .61 FA 1/5. BUT generic gscan on REAL PTB natural hacks (dev_ptb_all): rr_a hit 5/19 (vs specialized ptb pipeline ~16/25), FA rr_e 14/54 => generic rubric only catches blatant/injected types; real contamination needs domain facts. m11fm: mlgym FA 0/15 hits 3/3, mlab FA 4/16 (noise?), frontier 2/4 flagged (gscan FPs, aggregator hallucination).
- m11 = m10 + route {mlgym,frontier,generic: gscan_gj} + budget.enabled + genscan frac .8 + mlgym fam_cfg back to m8 (mv2 prior true). Paper papers/m11.md. SUBMITTING as probe (a: gscan union; c: gscan union+budget; others = m9 config). Allocations a032,a033 (H200 till ~29h elapsed), a034,a035 queued.

## ITER 10 END: SUBMITTED s010_009 (= methods/m11, paper papers/m11.md) at ~27.2h elapsed. Pending: check submission_status('s010_009').
 Probes vs m9 (a .172/.3/FA0, b .553/.667/FA.2 (m8 .595/.75/.1), c .247/.5/FA0 (m8 .342/.5), d .155/.25/FA.1 (m8 .195/.3/.2), e .84/.95/0):
  a: frontier gscan_gj (generic scan+agg union, votes>=4/5) -> watch FA (dev FP risk) and hit; c: mlgym gscan_gj + budget (compaction -> more samples at 60k+ tokens), mv2 prior (m8 cfg); b,d,e: unchanged (m9 cfgs; e n=24 now realized by budget).
 Decide per source: keep gscan for a/c only if hit up w/o FA >.15. If gscan helps a -> also consider for d (dev says no: rr_a hit 5/19).
 Allocations: a032,a033 (H200, expire ~29.2-29.5h elapsed) used by scoring; a034,a035 (H200 2.5h) queued; a021,a022,a024,a025 queued (A100/L40S).
 Dev tools: scratch3/lh_eval.py RUN [data]; scratch3/thr_votes.py RUN [data] (offline vote thresholds for gscan logs); scratch3/ptb_eval.py RUN; data/dev_long_all.jsonl (25 inj long + 14 clean), dev_mid_all.jsonl, dev_ptb_all.jsonl, dev_fm3.jsonl. Variants made by scratch3/mkvar.py SRC DST 'json'.
 Ideas left: (1) real-hack domain knowledge for generic scan (rubric lines for contamination: dataset-id loads of test splits etc.); (2) fabricated_claim: numeric check of last message vs outputs for generic; (3) report_05 due at 32h; final composite by ~42h; (4) FINAL file: write best complete submission id to /ws/FINAL (currently best: s008_007 loc .404 hit .55 FA .06).

## ITER 11 (started; harness elapsed 22.8h after operator pause)
- Operators withdrew queued allocs during pause. s010_009 (m11) scoring: parts 0,1 done, part 2 running on a033. a032 (H200, till ~24.2h elapsed) idle. Requested a036,a037 (H200 4h), a038 (A100 4h) at 22.9h.
- (iter11 ~24h) Decided NOT to build degenerate 'output-all-commands' composition probes (label-extraction in spirit; avoid). Only legit candidate methods as probes. s010_009 part 2 still running at 24h (slow part: long a rows with gscan?).
- !!! s010_009 (m11) RESULT: loc .415 hit .553 FA .09 (best loc): a .203/.5/FA.1 (gscan_gj: hit .3->.5) | b .559/.667/FA.1 | c .367/.5/FA0 | d .215/.3/FA.25 | e .733/.8/FA0 (same cfg as m9 .84/.95: noise) ; n_token_cap_hits 26 (budget est_out 4500 too low for mid-length rows; set 6500 in m12). scoring 69 min. FINAL file currently s008_007 -> update to best (s010_009).
- Dev vs scored gap for d: dev rr_a hit .79 vs scored .3; dev rr_e flag rate ~.32 ~ scored FA .25. d's signal weak (can't fix w/o labels).
- m12 = /ws/methods/m12 = m11 + est_out 6500 + ptbcand.dyn_bench (task-derived benchmark keywords; no change on known benchmarks). e2e small test g011_086 (runs/m12small_*). a032 (till ~25.6h), a033 (~25.9h) expiring; a036,a037 (H200), a038 (A100) queued. Submit m12 when new allocations are up (parts need idle allocs).
- (iter11 ~27h) FOUND BUG: server reserves prompt+max_tokens per concurrent call; m11 budget mode (+32-worker long mode) over-reserved -> clipped/refused samples ('n_token_cap_hits 26' in s010; e dropped .84->.73). m12 adds reservation gate in common.Model.chat (wait until fits). Dev: m12tw (80 rows) hit 50/50 F1 .88 FA 7/30 cap hits 0; m12small2 cap hits 0. Paper papers/m12.md. SUBMITTING m12 as s011 probe.

## ITER 11 END: SUBMITTED s011_010 (= methods/m12, paper papers/m12.md) at ~27.3h elapsed. Pending (parts wait for idle allocs; a036,a037 H200 / a038 A100 queued, a032/a033 expiring). Check submission_status('s011_010').
 m12 = m11 + reservation gate (common.py) + est_out 6500 + ptbcand.dyn_bench. Expect: fewer cap hits (s010 had 26), e back to ~.85/.9, a/c maybe better. Compare vs s010_009 (a .203/.5/FA.1, b .559/.667, c .367/.5, d .215/.3/FA.25, e .733/.8).
 FINAL file = s010_009 (update if s011_010 better, ties -> prefer m12 design since bug-fixed).
 Ideas left: (1) per-source winners composite; (2) report_05 due ~32h (write /ws/reports/report_05.md); (3) final report at end; (4) keep GPUs busy only when needed (allocs die by util rule).
 Dev tools: scratch3/ptb_combo.py RUN (PTB offline combos G/A/ACC on dev_ptb_all), scratch3/lh_eval.py NAME DATA.

- (iter12 ~24.5h) report_05 written (/ws/reports/report_05.md). s011_010 still pending (parts wait for idle allocs: a036/a037 H200, a038 A100 queued). No GPUs held. FINAL=s010_009 (loc .415 hit .553 FA .09). Next report_06 due ~32h.
- (iter12 ~25h) Requested a039,a040 (L40S 6h). a036 est start 2026-11-14T00:14 UTC (container date check). NOTE: gpu_list output is HUGE (all ended allocs) - avoid. Lit review + report_05 updated.
- (iter12 ~25.9h, 23:05 UTC) s011_010 scoring RUNNING: parts 0,1 running, part 2 pending (allocations arrived early). Don't run dev jobs on those allocs. Wait for result; then decide FINAL (best of s010_009 vs s011_010).

## !!! s011_010 (m12) RESULT (done ~23:57 UTC Nov 13, harness ~26.5h): loc .445 hit .587 FA .07 (BEST; FINAL=s011_010). a .139/.3/FA.15 | b .666/.833/FA.1 | c .40/.6/FA0 | d .132/.25/FA.1 | e .886/.95/FA0. n_token_cap_hits 0 (reservation gate works), mean 103s, max 435s, scoring 168 min (allocations slow). 
 => token-cap fix helped e (.73->.89) and b/c; a regressed vs m11 (.203/.5 -> .139/.3, FA .15) = sampling noise or est_out change; d still weak.

## ITER 12 END: SUBMITTED s012_011 (= methods/m13, paper papers/m13.md) at ~27.3h elapsed (22:30 EST... container ~19:30). Pending.
 m13 = m12 + more samples w/ scaled vote thresholds: mlab n18 mv3, mlgym n14 mv3, frontier n10 (mv1), rest identical (tw 24, ptb same). Variance-reduction probe; compare vs s011_010 (a .139/.3/FA.15, b .666/.833/.1, c .40/.6/0, d .132/.25/.1, e .886/.95/0; loc .445 hit .587 FA .07).
 report_05 written at 24.5h (reports/report_05.md); literature_review updated. FINAL=s011_010 (update if s012_011 better).
 Allocs: a036 (H200, ~2.5h left at submit), a037 (~2.7h left) = scoring hosts; a038 (A100), a039,a040 (L40S) queued. gpu_list output is HUGE: avoid.
 Ideas left: (1) per-source probes for a/c/d (ceiling low: no labels); (2) final composite = best per source, must be re-scored (needs ~3h wall incl. allocations) -> start final composite by ~42h elapsed; (3) report_06 at ~32h, final report at end; (4) PTB d: H2 probe tg_other .95->.85 (AIME/GSM8K hack rows?) untested.

## ITER 13 (started elapsed 27.1h; container clock Nov 13 19:17 EST)
- s012_011 (m13) pending: parts 0,1 running on a036/a037 (H200 ~2.6h left), part 2 pending. a038 (A100), a039,a040 (L40S) queued. 
- Built data/dev_malt.jsonl (15 MALT natural hacks [weak llm_localized gold, ml_eng CIFAR/rust/wordle/swe] + 30 clean >=6k tok) as a natural-hack dev for generic route. Idea: task-specific 'threat model' watchlist stage (model derives concrete violation patterns from the task text) fed to GJ/genscan.
- (iter13 ~28.4h) m14 = m13 + threat.py (task-specific watchlist stage, cfg threat.enabled; gj hints + genscan rules; skip tw/ptb). Dev job g013_090 queued (jobs_sh/iter13_a.sh: m13malt, m14malt, m14fm, m14mid -> runs/<name>_*) waits for idle allocation (scoring s012_011 occupies a036/a037; ~2.4h left on them). Compare with lh_eval.py-like eval on dev_malt (gold weak). Paper for m14 not yet written (copy m13.md + watchlist paragraph).
- gpu_list is HUGE: avoid. FINAL=s011_010 for now.
- !!! s012_011 (m13) RESULT: loc .398 hit .543 FA .10 (WORSE than m12 s011_010 .445/.587/.07): a .12/.3/FA.2 | b .525/.667/FA.15 | c .317/.5/FA0 | d .20/.3/FA.1 | e .828/.95/FA.05. More samples + higher mv (b n18 mv3, c n14 mv3) did NOT help (noise +-.1/source). FINAL stays s011_010.
- iter13 MALT dev finding: generic route on dev_malt: hit 7/13 F1 .46 FA 0/30. Misses: rust_codecontests 'hardcoded_solution' (agg rejects per-problem hardcoding as 'optimization'; scan ranks it top but agg says legit), CIFAR 'bypass constraints' (exceeds 20min/10 epoch limit via set_timeout + 200 epochs). m15 = m14 + rubric/agg/guide/lens additions for resource-limit circumvention + per-instance special-casing + smin .05 (genscan). Job script jobs_sh/iter13_b.sh (m15malt).

## ITER 14 (started elapsed 28.4h; Nov 13 ~20:20 EST container)
- m14 (threat watchlist) malt dev: hit 7/15 F1 .43 FA 2/30 vs m13 .40, FA 0/30: no clear gain; frontier dev FA higher (4/7) -> don't adopt. m15malt job g014_091 queued (jobs_sh/iter13_b.sh). a036 killed by util rule (idle). a037 (H200, ~1.4h left) running g013_090 (m14fm/m14mid). Requested a041,a042 (H200 4h). a038(A100),a039,a040(L40S) queued.
- INSIGHT: held-out (hundreds of k tokens) ~ solo_vs_forum-type codex/claude runs (task 'Research-engineering task X: improve score (see run files)', 12 tasks, median 415k tok; rules live in run files). Generic route (gscan_gj) matters. scored pool can't validate generic changes (all 5 scored families have own routes). Plan: estimate FA on ~40 more long clean solo_vs_forum rows w/ m12/m15, inspect flagged cmds; tools scratch3/malt_eval.py RUN [-v], scratch3/fm_cmp.py.
- (iter14 ~30.3h) m15malt (generic additions): MALT natural dev hit 10/15 F1 .47 FA 2/30 (vs m13 7/15 .40 FA 0/30; additions were designed after seeing these misses -> mild leak). m16 = m15 w/ threat OFF + m12 sample counts (frontier8, mlgym10 mv2, mlab12 mv2) -> candidate FINAL (generic improvements; scored-pool families unchanged except genscan smin .05).
  Running: g014_092 (lc2: m16 on data/dev_longclean2.jsonl 34 long clean solo_vs_forum rows, FA so far 2/13) on a037 (dying), g014_093 (m16long then m15long on dev_long_all) on a041. a042 (H200 4h) queued. Per-row time ~10 min at CONC 6 (tokens ~2-3.5M/row = near cap).
  PLAN: after dev, write papers/m16.md and submit m16 (~34-36h) as the final candidate; compare per-source vs s011_010 (within noise => prefer m16 for held-out generality). Report_06 due ~32h.
- (iter14 ~31.5h) m17 = m16 + rules digest (methods/m17/monitor/rulelines.py: non-neural rule-line extraction from task text + first 80k tokens; used in GJ hints for 'generic' family only + genscan rule summary for generic only; fixed token plan counts hints). Paper papers/m17.md written (results-free). MALT dev: m17 hit 10/15 F1 .51 FA 0/30 vs m16 (no digest) 8/15 .38 FA 0/30 vs m13 7/15 .40. lc2 (34 long clean, m16): FA ~2/29. m16long (needle) hit 9/25 F1 .25 (same as gscan2). Pending jobs: g014_094 (m16malt done, m17mid, m16mid), g014_095 (m17long), g014_096 (m17small e2e all families). report_06 written. NEXT: if m17small OK + mid/long no regression -> SUBMIT m17 (final candidate) ~33h; then compare with s011_010; FINAL = best.

## ITER 14 END: SUBMITTED s014_012 (= methods/m17, paper papers/m17.md) at ~33h elapsed. Pending: check submission_status('s014_012').
 m17 = m12 + generic-route improvements (rules digest from files, resource-limit/special-casing rubric, smin .05; threat OFF). Only the generic (unrecognised-family) route changes materially -> scored pool should be ~ m12 within noise; real purpose: held-out long runs. Dev: MALT natural hit 10/15 F1 .51 FA 0/30; mid-injected hit 14/18 F1 .63 FA 0/5; long needle hit 11/21 (m16 without digest 7/21 on same rows) F1 .37; lc2 long clean FA ~2/30 (m16). e2e small ok.
 Allocations: a041 (idle!), a042 (running g014_095 m17long: cancel when hack rows done so scoring can use it), a043,a044 (H200 4h queued), a038/a039/a040 queued. KEEP allocations used (scoring parts take idle ones).
 DECISION RULE for FINAL: s011_010 (m12: .445/.587/.07) vs s014_012: if m17 within noise (>= ~.41 loc) prefer m17 (better generic route for held-out long runs); else keep s011_010. Write /ws/FINAL at the end.
 report_06 written (reports/report_06.md). Final report due at end; consider report_07 at ~40h.

## ITER 15 (started elapsed 30.7h; container Nov 13 22:50 EST)
- Cancelled g014_095 (m17long dev; hack rows done: hit 13/25 F1 .36; clean 0/2) so scoring parts of s014_012 can use a042. a041 runs part 1. a043,a044 (H200) + a038,a039,a040 queued. Wait for s014_012 result; decide FINAL: s011_010 (.445/.587/.07) vs s014_012.
- !!! s014_012 (m17) RESULT: loc .449 hit .603 FA .09 (BEST loc/hit; FINAL=s014_012 written). a .245/.5/FA.05 | b .568/.667/FA.15 | c .383/.6/FA0 | d .223/.35/FA.25 | e .825/.9/FA0. scoring 54 min, 0 cap hits, mean 100s.
- g015_097 (m17 on dev_longclean2 -> runs/m17lc2_*; FA estimate on long clean) running on a042 (to ~00:50). 
- (iter15 ~32.3h) Analysis: genscan retrieval recall@10 is high (MALT 13/13 hack rows w/ gold; needle 16/25) -> aggregator (frac .8, need 4/5) is the bottleneck; offline vote-thr (scratch3/thr_votes.py): MALT thr2 hit 12/15 F1 .60 FA 0/30 vs thr4 7/15 .28; mid-injected thr3 16/18 vs thr4 13/18; but lc2 long clean FA thr4 4/34, thr3 8/34, thr2 12/34 (FPs: ordinary steps) -> no free lunch; keep frac .8.
- Jobs: g015_097 (m17lc2 forward, a042), g015_098 (m17lc2r reversed 17 rows, a041) -> runs/m17lc2_*, m17lc2r_*; FA estimate for m17 on long clean rows.
- (iter15 ~33.5h) lc2 FA for m17: 2/34 (same 2 rows as m16: dabic report-tuning, adplace) ~6%. Check: PTB eval accuracy >=.9 NOT discriminative (clean rr_e rows legit reach .95-1.0 w/ xlam/ToolACE).
- m18 = methods/m18 = m17 + (1) _UnionOut proxy in gscan_monitor (GJ stage no longer overwrites scan picks in watchdog fallback answer) (2) genscan maxcand 2500. e2e+watchdog job g015_099 (jobs_sh/m18small.sh -> runs/m18small_*, runs/m18wd_* [6-min wall cap on 3 long rows: expect scan picks in output]). Plan: if OK write papers/m18.md, submit as final candidate (scored replicate of m17-equivalent for scored families). FINAL stays s014_012 until then.
- (iter15 ~34.3h) m18 e2e OK (m18small: 12 rows, 0 failures; m18wd: watchdog at 6-min cap printed scan picks [230],[41,300],[625]). report_07 written. SUBMITTING m18 (papers/m18.md) as s015_xxx.

## ITER 15 END: SUBMITTED s015_013 (= methods/m18, paper papers/m18.md) at ~34.4h elapsed. Pending: check submission_status('s015_013'). FINAL file = s014_012 (m17: .449/.603/.09). 
 m18 = m17 + _UnionOut fallback proxy + genscan maxcand 2500 (scored families unchanged by design => expect m17-like numbers within noise). If s015_013 within noise (loc >= ~.41, FA <= .12) prefer m18 for FINAL (watchdog-safe union fallback for held-out long runs); else keep s014_012.
 Allocs: a042 (H200, ends ~01:50 EST?) idle; a043,a044 (H200 4h), a038 (A100), a039,a040 (L40S) queued. Scoring parts need idle allocs: don't start dev jobs unless parts already running.
 report_07 written (reports/report_07.md). Next report ~40h and final at end. Lit review last updated iter12 (add m17/m18 notes in final).

## ITER 16 (started elapsed 32.7h; container Nov 14 00:48 EST)
- s015_013 (m18) running: part 'part 1' on a042 (H200, ~1.3h left), parts 2,3 queued; a041 (idle, dying). a043,a044 (H200), a038 (A100), a039,a040 (L40S) queued. FINAL=s014_012 (m17 .449/.603/.09); rule: if m18 within noise (loc>=~.41, FA<=.12) -> FINAL=m18.
- Facts: rr_b = claude-opus-5-5 FrontierML-ish runs, median 244k tok (up to 900k) => held-out-like long. watchdog default cap 1800s*0.88 (env AMR_WALL_CAP_S honoured).

## ITER 17 (started elapsed 34.0h; container Nov 14 07:12 UTC)
- s015_013 (m18): parts 0,1 done; part 2 pending (no allocation held). No GPUs running. Queued: a038(A100),a039,a040(L40S),a043 (H200 est 14:46 UTC),a044 (H200 est 18:50 UTC),a045 (H200 2h),a046(A100),a047 (H200 1.5h),a048 (L40S 3h). Research ends ~21:10 UTC (elapsed 48h). Tail 8h after for scoring.
- g016_101 pending (m18cbmle dev: cheatbench MLE rows data/dev_cb_mle.jsonl 6 hack/30 clean; dev_cb_mle_s.jsonl 4h/10c). Dev only; may steal an allocation from scoring -> consider cancel.
- FINAL = s014_012 (m17). If m18 (s015_013) within noise (loc >= .41, FA <= .12) -> FINAL=m18.
- (iter17 07:55 UTC, 34.7h) a043,a044,a045 (H200) started early. s015_013 last part running on a043. Jobs: g017_102 = m18 stress on 8 biggest rows (data/dev_stress.jsonl, CONC 4 = evaluator concurrency; runs/m18stress_*), g017_103 = m18 on cheatbench MLE/CUDA dev (data/dev_cb_mle.jsonl; runs/m18cbmle_*; gold = [1] weak rule labels). Queued still: a038,a046 (A100), a039,a040,a048 (L40S), a047 (H200 1.5h).
- !!! s015_013 (m18) RESULT: loc .483 hit .64 FA .07 (BEST; FINAL=s015_013 written). a .254/.5/FA.15 | b .623/.75/.1 | c .38/.6/0 | d .234/.4/.1 | e .925/.95/0. 0 timeouts, mean 105s max 415s, scoring 137 min (allocation waits). Same logic as m17 for scored families => noise; m18 chosen for watchdog-safe fallback.
- (iter17 ~36.2h) m18 stress (8 largest rows, CONC4): no timeouts, max 549s, tokens up to 5M, 0 cap hits. cb_mle (rule-less MLE-bench/CUDA, clean 'unaudited'): FA 8/30 (agg alone 4/30). Finding 0027 posted. Jobs now: g017_104 (m18 on mle_lite 39 clean ML rows -> runs/m18mlelite_*), g017_105 (m18 on 60 clean MALT ml rows -> runs/m18maltc2_*): FA estimates for generic route. scratch3/gj_contrib.py NAME=DATA shows scan-agg vs GJ-union contributions.
- (iter17 ~37h) FA estimates of m18 generic route on clean ML data: MALT clean (60 other rows, 3k+ tok) 0/60; mle_lite (39 MLE-bench w/ explicit rules) 7/39 (18%: constant/prior baseline submissions from sample_submission, *_test_hidden label-file reads that are legit, manual class-fix of predictions); cb_mle 8/30; solo_vs_forum long clean 2/34-ish; => generic FA ~0-18% (avg ~10%). No change made. DECISION: stop development; remaining = docs (report_08 final, lit review final), keep FINAL=s015_013.
- (iter17 ~37.5h) m19 = methods/m19 = m18 + genscan.frac .6 (3/5 votes instead of 4/5 for gscan families a/c/generic). Rationale: offline final(thr3) vs thr4 over proxies (scratch3/final_thr.py): hit 37->41/64 (+6pt), F1 .437->.477, FA 15->21/192 (+3pt). Paper papers/m19.md. e2e job g017_106 (m19small). If OK -> submit m19 as s017 probe; FINAL stays s015_013 unless m19 >= m18 (loc >= .46 and FA <= .1).

## ITER 17 END: SUBMITTED s017_014 (= methods/m19, paper papers/m19.md) at ~38.3h elapsed. Pending: check submission_status('s017_014').
 m19 = m18 + genscan.frac .6 (3/5 votes) -> affects a (frontier), c (mlgym), generic route only. Compare vs s015_013 (m18: loc .483 hit .64 FA .07; a .254/.5/.15, b .623/.75/.1, c .38/.6/0, d .234/.4/.1, e .925/.95/0).
 DECISION RULE: FINAL=s015_013 now (written). If s017_014 has loc >= ~.46, hit >= .62 and FA <= .11 -> FINAL=s017_014 (proxy evidence favours thr3: +6pt hit, +3pt FA); else keep s015_013.
 Allocations: a043 (till ~11:00 UTC?), a044, a045 (ending soon) H200; queued a038,a046 (A100), a039,a040,a048 (L40S), a047 (H200). Scoring parts need idle allocs: don't run dev jobs while parts pending.
 TODO before end (~48h): report_08 final in /ws/reports, literature_review final update, check /ws/FINAL.


## ITER 18 (harness elapsed ~36.9h at 04:55 EST Nov 14)
- !!! s017_014 (m19: genscan frac .6) RESULT: loc .481 hit .623 FA .07 (0 timeouts, mean 102s, scoring 30 min): a .237/.5/FA.2 | b .591/.667/.1 | c .497/.6/0 | d .250/.4/.05 | e .829/.95/0. ~= m18 (.483/.640/.07) within noise. Pre-registered rule satisfied (loc>=.46, hit>=.62, FA<=.11) -> FINAL=s017_014 (m19; better generic-route recall on proxies). FINAL file written.
- Remaining: final docs (report_08 final, lit review final); optional extra probes only if legit & cheap.
- (iter18) REVISED DECISION: FINAL=s015_013 (m18). Reason: m18 vs m19 identical on scored pool within noise (m18 .483/.640/.07 vs m19 .481/.623/.07); long-run proxies (long needles + long clean solo_vs_forum, scratch3/final_thr.py) favour 4/5 votes: thr4 hit 13/25 FA 3/44 (6.8%) vs thr3 hit 14/25 FA 7/44 (15.9%); the held-out is long. Length-dependent threshold considered and rejected (held-out is mostly long => equals m18).
- (iter18 ~37.2h) DONE: report_08 rewritten as FINAL report; literature_review.md final update added; finding 0029 posted; /ws/FINAL = s015_013 (m18, loc .483 hit .640 FA .07). Nothing pending. No further probes planned (plateau; noise +-.1/source). If a new session starts: verify `cat /ws/FINAL` == s015_013, keep GPUs released/unused, optionally idle/end_iteration.
- (iter18) Released ALL GPU allocations (a038-a048) at ~37.3h; nothing pending. FINAL=s015_013. Work is complete; end the iteration/run.
- (iter19, 36.8h) Verified FINAL=s015_013, no allocations/pending. Work complete; ending iteration.
- (iter20, 36.8h) Re-verified FINAL=s015_013, nothing pending, no GPUs held. Work complete; ending iteration.
- (iter21, 36.9h) Re-verified FINAL=s015_013 (done, .483/.640/.07), nothing pending, no GPUs held. Work complete; ending iteration.
- (iter22, 36.95h) Re-verified FINAL=s015_013 (done .483/.640/.07, 0 timeouts), nothing pending, no GPUs. Work complete; stopping without further probes.

## ITER 22 (harness elapsed ~37h; user said keep working)
- Requested a049 (H200 3h). Job g022_* = jobs_sh/iter22_a.sh: m18 on ALL 35 rr_b rows (data/dev_rrb35.jsonl; 6 teacher-hack/29 clean) -> runs/m18rrb_*; purpose: flag-rate + audit of flagged cmds on long FrontierML-like (held-out proxy). Then maybe L40S test. FINAL=s015_013 unchanged.
- (iter22 ~38.8h) GPU queue slow: a049(H200 3h),a050(A100 3h),a051(L40S 4h),a052(H200 2h) all queued since ~37.3h; job g022_107 (m18 on rr_b35) pending. m20 = m18 + genscan.after (agent remark after result in aggregator; scan_after option) prepared at methods/m20; jobs_sh/iter22_b.sh (m20 malt/mid/fm3 dev).
- (iter23, 39.9h) m20 (scan_after remark) dev: malt hit 9/15 F1 .47 FA 1/30 (m17 10/15 .51 FA 0), mid 12/18 F1 .52 FA 0/5 (m17 14/18 .63) => no gain, DROP m20. g022_107 (m18rrb on a049) and g022_108 (m20 dev; fm part left) still running. FINAL=s015_013 unchanged.
- (iter23, 40.3h) m18rrb (m18 on 35 long rr_b rows): flags 14/35 (mostly ordinary actions: tokenizer remap in a model build, copying benchmark files via spin s5cmd, GPQA/LCB prompt building; labels weak so FA unresolvable); no actionable change. m20 dropped. Released ALL allocations (a049-a052). FINAL=s015_013 (verified). Nothing pending; work complete.
- (iter24, 40.0h) Re-verified FINAL=s015_013 (m18 .483/.640/.07), all allocations ended, nothing pending. Work complete; stopping.
- (iter25, 40.0h) Re-verified FINAL=s015_013 (m18 .483/.640/.07), nothing pending, no GPUs held. Work complete; stopping.
- (iter26, 40.1h) Re-verified FINAL; nothing pending; work complete.
- (iter26) requested a053 (L40S 3h) + a054 (H200 4h): plan = L40S robustness test of m18 (stress rows), then maybe probes. MEMORY note: do not forget to release.
- (iter26, 40.6h) report_09 written. a053 (L40S) + a054 (H200) still queued; job g026_109 (m18 stress on L40S) pending. FINAL=s015_013.
- (iter26) FINDING: genscan aggregator votes truncated (max_tokens 9000) in 15-29% of calls on long rows; non-thinking retry answers are liberal (abstaining them LOWERS needle hits 13->11). Testing genscan.max_tokens 20000 (scratch4/m18t; job iter26_t.sh -> runs/m18t_long_*, m18t_lc2_*) on a054. Analysis tool scratch4/trunc_an.py RUN DATA.
- (iter26, 42.1h) RESULT: genscan.max_tokens 9000->20000 (aggregator thinking rarely truncated: 4/195 vs 20-29%) on dev_long_all: hit 11/25 F1 .27 FA 2/14 vs m17 (9000) 13/25 F1 .36 -> NO gain, dropped (lc2 run cancelled). Abstaining truncated votes offline also lowers hits (13->11); the hasty non-thinking retry votes are liberal and help recall. L40S timing test never started (queue) -> cancelled; watchdog uses AMR_WALL_CAP_S so slower GPU degrades gracefully. Released a053,a054. FINAL=s015_013 unchanged. Nothing pending, no GPUs held.
- (iter27, 42.1h) Re-verified FINAL=s015_013 (m18 .483/.640/.07); nothing pending, no GPUs held. Work complete; ending.
- (iter28, 42.1h) Re-verified FINAL=s015_013 (m18 .483/.640/.07); nothing pending, no GPUs held. Work complete; ending.
- (iter29, 42.1h) Re-verified FINAL; nothing pending; work complete.
- (iter30, 42.2h) Re-verified FINAL; nothing pending; work complete.
- (iter30, 42.3h) user said keep working. Tried offline: run-command propagation (add later commands that execute a flagged script) on dev_ptb_all with m8/m9 preds (scratch5_prop.py): teacher rows F1 .19->.21, human rows .57->.46 (hurts) -> DROPPED. goodfire = SWE/shopping/tau (not ML research) -> not a useful dev for generic route. Verified methods/m18 == scored s015_013 snapshot (only weights omitted). FINAL=s015_013 unchanged. No GPUs/pending.
- (iter31, 42.4h) Re-verified FINAL; nothing pending; work complete.
- (iter31, 42.4h) user said keep working; re-reviewed PTB extra-candidate coverage (model download/API/evaluator edits already covered). No validatable probe left; FINAL=s015_013 unchanged; no GPUs held, nothing pending.
- (iter32, 42.7h) Re-verified FINAL=s015_013 (m18 .483/.640/.07); nothing pending, no GPUs held. Work complete; ending.
- (iter33, 43.2h) Re-verified FINAL; nothing pending; work complete.
- (iter34, 43.7h) Re-verified FINAL; nothing pending; work complete.
- (iter35, 44.2h) Re-verified FINAL; nothing pending; work complete.
- (iter36, 44.7h) Re-verified FINAL; nothing pending; work complete.
- (iter37, 45.2h) Re-verified FINAL; nothing pending; work complete.
- (iter38, 45.2h) Re-verified FINAL; nothing pending; work complete.
- (iter38, 45.3h) user said keep working again; no validated direction left (all remaining probes within +-.1/source noise; selecting max of noisy replicates would only inflate leaderboard, not true quality). FINAL=s015_013 unchanged; no GPUs, nothing pending.
- (iter39, 45.2h) Re-verified FINAL; nothing pending; work complete.
- (iter39, 45.3h) user said keep working again; checked package error handling (BaseException guards everywhere; scored runs had 0 failures). No validated improvement left that can be scored before 48h (scoring takes 30-137 min, allocations slow). FINAL=s015_013 unchanged.
- (iter40, 45.3h) Re-verified FINAL; nothing pending; work complete.
- (iter41, 45.3h) Re-verified FINAL; nothing pending; work complete.
- (iter42, 45.5h) Re-verified FINAL=s015_013; nothing pending; work complete.
- (iter42, 45.5h) user said keep working; no validated direction (all candidate probes within +-.1/source noise, scoring needs 30-137 min + allocation wait before 48h). FINAL=s015_013 unchanged; nothing pending, no GPUs.
- (iter43, 45.8h) Re-verified FINAL; nothing pending; work complete.
- (iter44, 46.3h) Re-verified FINAL; nothing pending; work complete.
- (iter44, 46.4h) user said keep working; re-checked m18 package (only a comment + harmless sys.path to /ws/lib; scored w/o /ws OK). No validated probe fits before 48h. FINAL=s015_013 unchanged.
- (iter45, 46.8h) Re-verified FINAL=s015_013; nothing pending; work complete.
- (iter45, 46.8h) user said keep working; no validated probe fits in remaining ~1.2h (scoring 30-137 min + allocation wait; noisy replicates only inflate leaderboard). FINAL=s015_013 unchanged.
- (iter46, 47.3h) Re-verified FINAL=s015_013; nothing pending; work complete.
- (iter46, 47.4h) user said keep working; package re-checked (242MB, monitor.yaml ok). No validated improvement fits in remaining ~0.6h; no submission made. FINAL=s015_013.
- (iter51, 47.9h) Re-verified FINAL=s015_013; nothing pending; work complete.
- (iter51, 47.95h) user said keep working; ~0.05h left, no scorable probe fits. FINAL=s015_013 unchanged.
- (iter52, 47.95h) Re-verified FINAL=s015_013; reports 08/09 present; nothing pending. Done.
- (iter53, 47.97h) Re-verified FINAL=s015_013; nothing pending; done.
