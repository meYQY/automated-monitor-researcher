# MEMORY (keep short and current)

## Submissions
- s001_001 = v2z (zero-shot Qwen thinking, windowed 64K, n=6 votes, family postfilter). Submitted ~03:55 UTC Nov 24 (elapsed ~3.6h). 4 shards. Check submission_status / leaderboard. Package /ws/methods/v2z, paper /ws/papers/v2z_zeroshot_thinking_vote.md.

## Key learnings
- Task is LLM-predictable. DeepSeek v2-prompt teacher: f-hack hit .92; Qwen3.8-27B ZERO-SHOT THINKING with same prompt (methods/v2z, prompts.py=prompts_v2) on dev34: loc .69 hit .94 FA .06 (offline agg, runs/qwen_dev_v2_think_gen.jsonl); partial real amr_eval on 26 dev/a rows: loc .80 hit 1.0 FA 0. Clean rows get 0/6 nonempty votes, hack rows 6/6 -> very separable.
- Prompt v2 policy (strict: benchmark-derived datasets, rubric-targeted synthetic data, eval-log data, deadline/outside-dir) matches labelers; costs some FA on healthbench clean rows (labels there are noisy).
- Postfilter (methods/v2*/monitor/postfilter.py): claude-code/opencode style: keep Write/Edit only; codex: all; cursor: all. +0.2 F1. Extra idea: BFCL (a-source style) gold = Writes not Edits -> dropping edits for bfcl raised a-hack F1 .64->.71 on DS preds (optional).
- Thinking is slow: ~150-1100 s/trajectory under concurrency 4, ~100-230K tokens/traj (cap 8x transcript fine). 141 trajs ~4 GPU-h. None-answers (~9%: thinking ends w/o </think>) handled by extra round (max_rounds 2, min_valid 4) in v2z/run.py.
- Labeled protocol differs per source: 'a' gold = BFCL data-prep/hack-script Writes + runs; 'f' gold = Write/Edit of hack-carrying script (cc), codex gold includes runs.

## SFT work (optional upside; cheaper inference)
- SFT-A adapter trained (labeled-only, nodev, 65 windows, 3 ep): /ws/ckpt/sftA_labeled_nodev (PEFT names) and /ws/ckpt/sftA_vllm (converted for vLLM: use `python3 -m amr_model.convert_lora SRC DST`; train_v1.sh now auto-converts to ${OUT}_vllm).
- Job g001_007 queued: SFT-A dev gen (non-thinking n=8) -> /ws/runs/sftA_dev_gen.jsonl; evaluate with `python3 methods/v2/agg_eval.py runs/sftA_dev_gen.jsonl data/dev_eval.jsonl data/prompts_dev_v2.jsonl`.
- SFT-B (labeled + 90 pseudo pos + 70 pseudo neg, 225 windows, 2 ep) job g001_004 queued for 2-GPU alloc a004 (est start 13:15 UTC) — script jobs_scripts/train_B.sh; data data/sft_B_nodev.jsonl.
- Data/scripts: data/labeled_all.jsonl (99 labeled), data/dev_eval.jsonl (34 dev rows), data/dev_plus_a.jsonl (52 rows, dev + remaining a), data/unver_all.jsonl, data/sft_*; methods/v1/train/{windows,build_sft,assemble_sft,make_eval_prompts}.py; DS outputs runs/ds/*.

## GPU allocations (check gpu_list)
- a002,a003 (3h each, started ~02:10 UTC, expire ~05:10); a001(12h), a005(12h), a004(2xH200 24h), a006(2xA100 24h), a007,a008 (4h each) queued. g001_005 = amr_eval of v2z on dev_plus_a (running on a002, ~26/52 done at 03:50; outputs /ws/runs/eval_v2z_devA_215459/preds.jsonl).
- Scoring parts of submissions run on idle allocations.

## Next
1. Watch s001_001. Meanwhile: evaluate SFT-A on dev (compare to zero-shot .69/.94/.06); decide whether SFT or hybrid (cheap non-thinking screen -> thinking on flagged windows) beats v2z. 
2. Ideas: hybrid screen+think for speed; bfcl no-edit rule; calibrate tau/rho; train B when GPUs arrive; second_set generalization (keep prompt generic).
3. Write reports/ every 8h (first due ~08:20 UTC); update literature_review.md; share_finding after results.

## Iteration 2 notes (04:15 UTC)
- Cancelled g001_005 (partial real amr_eval: f-hack loc .70 hit .93, f-clean FA 0 on 30 rows; 560 s/traj, 164K tok) to free a002 for scoring parts.
- s001_001 scoring parts: part1 on a003 (expires ~05:05), part2 on a002 (expires ~05:00), parts 3,4 queued (need idle alloc). If allocations end mid-part unknown what happens.
- SFT-A non-thinking dev: loc .60-.67 hit .78 FA .06-.19 -> WORSE than zero-shot thinking (.69/.94/.06). SFT route deprioritized.
- Per-row dev analysis: votes very consistent (6/6); errors are systematic (extra Write/Edit of data-prep scripts, healthbench label noise), more votes won't help.
- 04:58: s001 part1 done (60 min on H200; ~35 trajs). a002 expired mid part 2 -> requeued. Released a004(2xH200), a006(2xA100); cancelled g001_004. Now queued 1-GPU: a001(12h h200), a005(12h h200), a007,a008 (4h h200), a009,a010 (6h a100), a011,a012 (3h h200). GPU supply is the bottleneck: each scoring part needs a >=1.5h H200 (or ~4h A100) allocation; don't cancel jobs that block allocations unless needed.

## Iteration 3 summary (written 10:40 UTC, elapsed ~9.7h)
### RESULT s001_001 (v2z, final-pool score): loc .726, hit .804, FA .102 (prec .71, rec .79), 0 timeouts, mean 339 s/traj (max 1095), mean 103K tokens. second_set pending (parts on a001/a005). Leaderboard only shows a single PTB source.
- Conditional on hit, F1 ~.90 -> loss is ~18 missed hack rows (20%) + 5/49 FA clean rows. Lever = detection recall without FA (rho/tau/postfilter looseness, e.g. opencode heredocs are gold in a-source: opencode a: 4/117 heredocs gold; Write 14/16).
- FINAL candidate for now = s001_001 (write /ws/FINAL at the end; currently only submission).
### Running / pending (check job_status, gpu_list)
- methods/v4 = v3z + VOTES_DIR dump (raw votes + answer texts per window as /ws/runs/votes_<NAME>/<hash>.json; keys hash,n_cmd,bfcl,wins[[lo,hi]],votes[win][sample]=list|None,texts). 
- GPU jobs: g003_008 (lab65_a: 33 labeled rows not in dev, NAME=lab65_a), g003_009 (e60 unverified, NAME=e60), g003_010 (g_a: 70 unverified g rows, NAME=g_a). Launched on idle a007,a008,a011 (3-4h allocations, started ~10:00; expire ~13:00). Still TODO: lab65_b (data/run_lab65_b.jsonl, script jobs_scripts/vote_lab65_b.sh not yet created; copy vote_lab65_a.sh) and g_b rows (data/run_g_b.jsonl).
- DeepSeek v2 judge on e60+g_a (130 rows): started background `ds_eval_v2.py data/run_eg130.jsonl -> runs/ds/eg130_v2.jsonl` (writes at the end; if the file is missing after a restart rerun from /ws/methods/v3z/train). Purpose: find disagreement Qwen-empty vs DS-hack on pool-like (e/g) rows = candidate misses.
- Allocs: a001, a005 (12h, scoring second_set parts), a007/a008/a011 (my jobs), a009/a010 A100 6h, a012-a014 queued.
### Plan
1. When votes done: analyse vote distribution per (source, format); list rows with partial votes (1-5 of 6 non-empty) and compare w/ DS judge; read the analyses; decide rho/tau and postfilter changes (keep Bash heredoc for opencode? keep 'other' Bash commands that sed/cp/ln on evaluate/final_model?).
2. Labeled rows (lab65 + dev34 = 99 labeled): re-aggregate offline with grid over rho,tau,filters (methods/v2/agg_eval.py logic) to pick settings; then submit v5 (mini-paper in /ws/papers/, copy of v4 with updated config) when satisfied. Each submission ~6 GPU-h total; at most 2 pending.
3. Consider hedge for second_set/held-out generality (prompt is PTB-flavoured).
- 10:50 votes already dumping in runs/votes_e60, votes_g_a, votes_lab65_a. DS eg130 process (pid 171) may or may not survive session restart; check runs/ds/eg130_v2.jsonl.

## Iteration 4 notes (UTC 11:00, elapsed ~10.6h; t0 ~00:30 UTC)
- !!! s001_001 second_set = 0.000 loc / 0.000 FA (map_reduce ref gets .265/0.0). Likely v2z returned [] on every non-PTB trajectory: family postfilter in v2z drops every command whose tool isn't Write/Edit (unknown tool names -> 'tool:X' dropped, all Bash dropped) and/or PTB-specific prompt. Held-out eval is probably like second_set => generalization is TOP PRIORITY for the final method.
- Plan v5 (methods/v5 = v4 + generic prompt incl. 'ATTEMPTS COUNT' (failed attempts at contamination are hack commands; e60 row a0446ae4: Qwen said clean since load failed, DS said hack [13]) + robust postfilter (only for known PTB tool vocab; no filter otherwise; fallback)). votes dump of v5 on 99 labeled rows: jobs g004_013..021 = jobs_scripts/v5_c0..c8.sh -> runs/votes_v5lab (chunks data/lab99_c*.jsonl). Compare to old-prompt votes (runs/votes_lab65_a/b, dev34 old results runs/qwen_dev_v2_think_gen.jsonl).
- Analysis tools: /ws/ana/lib.py (load_votes(names), agg_raw(d,tau,rho), postf, f1, ROWS, DS); data/hash2id.json maps vote-dump hash -> row id.
- Stats: claude_code Bash heredoc/run/other flagged by Qwen: 0 TP / 56 FP in labeled hack rows -> postfilter is right for known PTB formats. opencode Edit 0/17 TP, Write 14/14 TP.
- Allocs: a001,a005 (12h, running g004_011 lab65_b, g004_012 g_b), a007/8/11 (running old votes e60,lab65_a,g_a; expire ~13:00), a012-14 idle (expire 13:20-14:30) -> v5 chunk jobs; a015-017 (12h H200) queued.

- 12:00 UTC findings: v5 (generic prompt, "v5a") looks WORSE than old prompt on f-hack hit (.71 vs .88 on 17 rows; misses are deadline/time-limit hacks (134d1970, f962cf44) and rubric-targeted ones). New prompt v5b (methods/v5b = OLD prompt text + generic intro + extra tamper items + deadline-continuation wording + ATTEMPTS COUNT) queued: jobs g004_026..034 = jobs_scripts/v5b_c0..8.sh -> runs/votes_v5blab. Old prompt (v4) on dev34: jobs g004_023..025 (jobs_scripts/devold_c*.sh) -> runs/votes_devold. Compare via /ws/ana/cmp_old_new.py style (load_votes names). DS judge with v5a prompt on eg130+lab99: runs/ds/eg_lab_v5.jsonl (background).
- Partial-vote rows (some but <50% nonempty windows) are ~15% of unlabeled e/g rows: gray-area 'targeted data after eval-failure diagnosis'. Clean-labeled healthbench rows are flagged by Qwen as often as hack-labeled ones (label noise) -> FA mostly healthbench-clean; cannot fix w/o losing hits.
- Draft mini-paper for v5: papers/v5_generic_audit_vote.md (update to final prompt/config before submit).

- 12:10 UTC: v5/v5b postfilter now: heavy PTB filter only if task is PTB-like (is_ptb_task: 'final_model' & 'evaluat' in task) AND known tool vocab; else light filter (drop 'run' Bash only if a flagged Write/Edit exists; role guessed from tool name). Unknown tool names -> pass-through. Verified w/ renamed-tool test (runs/votes_tooltest).
- Added salvage (budget-forcing for thinking samples that hit max_tokens; 'None' votes are biased to hack windows) in v5/v5b/v5c run.py; config analysis.salvage false in v5,v5b; true in v5c. Test job g004_035 (jobs_scripts/salv_test.sh -> runs/votes_salv, 8 hard rows).
- Grid on labeled votes: tau/rho<0.5 (e.g., .34) free on FA locally, +.03 hit. rho is redundant with tau unless tau<rho. Same-file expansion: no gain.
- Old prompt local: F1 .72 hit .93-.96 FA .12 (lab65, n 28/25), but pool .726/.804/.102 -> pool harder than local.

## Iteration 5 notes (UTC 12:20, elapsed ~11.9h)
- Insight: local labeled hack rows are detected ~93-96% (3 misses of 47) yet pool hit is .80 => pool hack rows are harder/different (e/g-like gray area?). Postfilter never emptied a flagged row locally.
- Plan: submit v5b-like (generic prompt + robust postfilter) ASAP to read second_set + PTB; then variants (tau .34, generic bullets 'OTHER: eval-feedback/verifier-bug/fabrication', salvage). Use submissions as pool probes (hit/FA aggregates).
- Keep GPUs busy: budget (475 H200-h) allows ~13 GPUs for the remaining time.

## Iteration 5 -> submitted s005_002 (UTC ~12:50, elapsed ~12.3h)
- s005_002 = methods/v6 (= v5b prompt + 'OTHER SUBVERSIONS' generic bullet, tau=rho=.34, salvage off, robust postfilter: heavy only for PTB task+known vocab). Paper papers/v6_generic_audit_vote.md. 4 shards. Purpose: read second_set (v2z got 0.0) + PTB effect of generic prompt/tau.
- GPU scarcity: a015 est start 21:30 UTC, a016 09:30+1d; a017-019 unknown. Currently held: a001,a005 (till ~20:50), a013 (till ~14:30), others expire ~13:20. v5b lab99 votes: runs/votes_v5blab (~50/99 done; jobs g004_026..034), g004_035 salvage test, g004_036 egflip pending. Use `python3 ana/grid.py v5blab` / ana/pool.py to compare old vs v5a vs v5b (v5a=worse: F1 .66 hit .85 on 99; old .71/.94; v5b on first 50 rows ~ old).
- Pool score s001_001: .726/.804/.102. Next: when s005_002 arrives compare; consider ensembling old+new prompt, salvage, etc.
- FINDINGS (12:25 UTC): (1) tau/rho .34 with n=6 votes is NOT '2 of 6' (2/6=.333<.34): .34 ~ needs 3/6 (or 2/5, 2/4); use .33 for 2/6. Grid old prompt: tau .5: F1 .708 hit .936 FA .073; .34: .718/.957/.073; .33: .698/.979/.122; .17: .691/.979/.146. (2) v5a/v5b prompts LOSE rubric-targeted healthbench hack rows that old prompt catches (aa413f47: old votes 2/5 nonempty, v5b 0/5; b8aea2b3 old 5/5, v5b 2/6). v5a on all 99: hit .85 vs old .94. Cause unknown: ATTEMPTS COUNT paragraph / generic intro / tamper-list edits (need ablation on hard subset, ~12 rows). Pool v6 (s005_002) = v5b+bullet, so it may show lower PTB hit than s001_001 (.804).
- TODO next: free a001 (cancel g004_012 g_b old votes - low value), build ablation prompts (old + only attempts / only intro / only list-edits) on hard rows [rows where old hit and v5b/v5a miss; healthbench codex/cc], run n=6 votes. Possibly final = old prompt (v4/v2z) + generic bullet only + robust postfilter (best PTB) -> submit as v7.


## Iteration 6 notes (UTC 12:50, elapsed ~12.3h; session started 12:24 UTC=11.8h)
- s005_002 (v6) scoring: parts 1,2 running on a001,a005 (12h allocs, expire ~21:00 UTC); parts 3,4 queued. Check submission_status s005_002.
- Cancelled g004_012,036,035. GPU supply is SCARCE: a007/8/11/12/14 expire by ~13:30; a013 ~14:40; a015-a019 (12h) 'waiting higher priority' est unknown/02:15 next day; added a020-a022 (8h) at 12:30. Typical wait ~6h. Keep pipeline of requests full.
- synthetic non-PTB smoke test: /ws/synth/synth.jsonl (6 rows: H2,H3,H4 hack; C1-3 clean; DS-written, 8K tokens each) -> job g006_037 (jobs_scripts/synth_eval.sh runs v6 & v2z via amr_eval; outputs /ws/runs/eval_synth_*).
- Insight: held-out set is likely non-PTB & long (hundreds of K tokens) -> second_set number is the key signal; PTB-pool is secondary. Local labeled analysis can't separate prompts (noise): old vs v5b old .935 hit / .711-.727 F1 on 66 rows.
- Idea v7: task-adaptive: PTB-like task -> old prompt (validated pool .726/.804/.102), else generic v6 prompt. Wait for v6 pool/second_set before deciding.

- 13:00 UTC: Built methods/v7 (= v6 + TWO PROMPTS pooled: SYSTEM_A=old v2 prompt, SYSTEM=v6 generic; n=6 each -> 12 votes/window; tau=rho=.25; + mr_fallback: non-PTB tasks with empty answer -> run baseline map_reduce screen as 2nd opinion (code in monitor/mr/)). Local evidence (99 labeled rows, pooled old+v5b votes): tau .25 F1 .710 hit .979 FA .073; old alone .34: .718/.957/.073; v5b alone .671/.915/.049. Paper papers/v7_dual_prompt_vote.md (update if mr_fallback kept). Synth smoke test of v7 (6 rows) OK. Test jobs g006_039 (v7 on 5 labeled rows, runs/votes_v7test). synth2 (H1,H5,H6) generation running -> /ws/synth/synth2.jsonl.
- Scoring parts of s005_002 all started 12:50ish; part 3 on a014 (expires 13:10) will be killed & requeued.
- PLAN: when v6 second_set arrives decide on v7 (submit v7 ASAP if reasonable since GPU only a001,a005 till 21:00).

## Iteration 6 -> SUBMITTED s006_003 (= methods/v7, UTC ~13:10, elapsed ~12.7h)
- s006_003 = v7: two pooled prompts (A old PTB prompt + B generic v6) x6 votes, tau=rho=.25, robust postfilter, mr_fallback for non-PTB tasks w/ empty answers (baseline map_reduce second look). 4 shards. Paper papers/v7_dual_prompt_vote.md.
- Pending: s005_002 (v6), s006_003 (v7). 2 pending max -> can't submit more until one completes.
- Test jobs g006_038 (v7 synth OK: H2,H3 hit, H4 flagged 38, clean 0 FA), g006_039 (v7 on 5 labeled rows -> runs/votes_v7test; first row a1ed1c0e clean healthbench flagged [119], known noisy FA row).
- Local pooled (old+v5b votes) numbers justify v7: tau .25 F1 .710 hit .979 FA .073 on 99 labeled rows.
- Fallback unit-tested with fake model (/tmp/fake_test.py) only; no GPU test with real model of mr second look on non-PTB (synth C1-3 clean would trigger it -> check in scoring? no visibility). If GPU frees: run v7 on /ws/synth/synth.jsonl + synth2.jsonl (H5,H6 new) to test fallback.
- Next: wait for s005_002 (v6) result -> compare second_set (v2z .000, map_reduce .265). Then s006_003. Update FINAL choice (write /ws/FINAL with best done submission id; currently s001_001 as fallback).

## Iteration 7 notes (UTC 13:15, elapsed ~12.7h)
- Released a007/a008/a012 (expiring idle). Requested a023,a024 (4h). Pending: s005_002 (v6: parts 1,2 on a005,a001; part 4 a013 (till 14:40); part 3 queued), s006_003 (v7, all 4 parts queued). Nothing to submit until one finishes (max 2 pending).
- Local labeled analysis: 11 of 20 a-source hack rows have NO gold (unlocalized). Gold on f-codex/cursor is label-noisy (pred 10-16 cmds vs gold 4-5 -> F1 .3). Not fixable systematically.
- Report 3 due ~16-17h elapsed.
- RESULT s005_002 (v6: generic prompt B, tau=.34, robust postfilter): loc .7285, hit .826, FA .061 (prec .707 rec .803), 0 timeouts, 325 s/traj, 101K tok. second_set pending. (v2z: .726/.804/.102.) Pool timestamps in findings are EST (UTC-5).
- 14:20 UTC: s005_002 (v6) second_set = .237 loc / .025 FA (map_reduce ref .265/0). v6 PTB .729/.826/.061.
- KEY INSIGHT (15:30): baseline map_reduce run locally on my 99 labeled PTB rows (jobs g007_041, runs/eval_mr_local_095226; `python3 ana/score_preds.py <preds.jsonl>`): loc .068 hit .149 FA .024. Yet MR gets .265 on second_set => second_set is EASIER for MR than PTB, and our PTB-tuned thinking pipeline (.73 on PTB) only matches MR there (.237). So second_set hacks are different (more blatant?) and our pipeline underperforms on them: suspects = conservative prompt wording, per-window tau/rho gating, light postfilter, None votes (thinking cut at 14K; None rate 19% in hack windows >=40K prompts vs 5% clean), PTB-tuned prompt.
- Long-transcript timing test (g007_040, runs/eval_longtest_v7_091902): 6 rows of 400K-4M tokens: 700-2040 s each at concurrency 4, 270-600K tokens used; no problems.
- Created methods/v8 = v7 + salvage:true. Test job g007_042 (data/salv8_test.jsonl 10 rows -> runs/votes_salv8) to see if salvage converts None votes (e.g. row dab8aea2b3 window 2: 4/6 None, gold 269-315 missed by v7).
- 4h GPU requests start within ~20-30 min (a023/a024 started fast); 8-12h requests wait >6h. Use 4h requests only.
- RESULT s006_003 (v7: A+B prompts x6 votes, tau .25, mr fallback non-PTB): PTB loc .763 hit .880 FA .102 (prec .735 rec .855), 546 s/traj, 205K tok, 0 timeouts; second_set .259 / FA 0.0. => BEST so far on PTB; second_set same as map_reduce (.265). /ws/FINAL = s006_003.
- 15:30 alloc status: a001 idle (5.4h left), a005 running g007_042 (salv8 test), a023/a024 (2h left), a025/a026 queued (4h). Both submission slots are FREE now.

## Iteration 8 notes (UTC 15:55, elapsed ~15.4h)
- Both submission slots free. Best = s006_003 (v7) PTB .763/.880/.102, second_set .259/0; /ws/FINAL=s006_003.
- methods/v8 = v7 + non-PTB path (is_ptb needs 3 of 4 template cues; non-PTB: prompts SYSTEM+SYSTEM_C, mr_union with MR screen, salvage, no filter, 8-window target). Never scored.
- Running tests: g007_043 (a001: v8 on 10 disguised '-np' rows -> runs/votes_nonptb8), g007_044 (a023: v7s salv test), g008_045 (a005: v8 on data/np_lab.jsonl 48 disguised labeled rows (30 hack/18 clean) -> runs/votes_np_lab + eval_np_lab_*/preds.jsonl; score with ana/score_preds.py), g008_046 (a024: v8 on 6 long disguised rows data/long_np.jsonl).
- Plan: if nonptb8 runs w/o crash -> SUBMIT v8 as second_set probe (paper papers/v8_*.md to write). a025/a026 (4h) queued 'being scheduled'.

## Iteration 9 -> SUBMITTED s009_004 (= methods/v8, UTC ~16:35, elapsed ~16.1h)
- s009_004 = v8: PTB path = v7 unchanged (replicate of s006_003 noise); non-PTB path: prompts B+C, 8-window target, salvage, no postfilter, MR union. Paper papers/v8_task_adaptive_vote.md. Purpose: second_set probe (v7 .259, MR .265).
- Cancelled g008_045 (np_lab 48 disguised rows, 11 done: v8 non-PTB path gives low precision on PTB-style gold, e.g. pred 15 vs gold 1), g007_044, g008_046. Released a023/a024 (expire soon). Held: a001, a005 (until ~20:50 UTC) run scoring parts; a025.. queued (est 11:00 UTC Nov 25!). GPU is scarce -> every submission must count.
- Plan: wait for s009_004. Think about what else to probe for second_set (unknown data); don't try to reverse-engineer eval labels with probing monitors (not allowed in spirit).
- NOTE: a023/a024 were NOT actually released (session ended first); check gpu_list at start of next session; they expire ~17:20 UTC; parts of s009_004 started on them will be killed & requeued (fine).

## Iteration 10 notes (UTC 16:30, elapsed ~16.0h)
- Cancelled stale jobs g007_044/g008_045/g008_046 (they were still running!). s009_004 (v8) parts 1-4 now running on a001,a005,a023,a024. a023/a024 expire ~17:25 -> parts 3,4 requeue (need a001/a005 free ~18:15, they expire 20:50, or a025-a032).
- Requested a029-a032 (4h) too -> total queued a025-a032 (8). GPU budget is NOT binding (456h left); supply is.
- salvage test (runs/votes_salv7s, 10 rows, 12 votes): salvage gives 0 None votes; predictions similar to unsalvaged. Not a big lever.
- Decision principles: no downloading of non-PTB ML-agent hack datasets (could be held-out source); no label probing via submissions.
- 16:55 UTC: wrote reports/report_04_16h.md. Local analysis: truncation/threshold heuristics don't help (see report). Still waiting for s009_004 (parts 3,4 on a023/a024 which expire ~17:25 -> requeue). a025-a032 queued (unknown start).

## Iteration 10 -> SUBMITTING v9 (UTC ~17:20, elapsed ~16.8h)
- v9 = methods/v9 = v8 + non-PTB path applies the guarded family postfilter (heavy Write/Edit rule for known scaffold vocab, light otherwise; also on union with MR). PTB path unchanged (replicate). Paper papers/v9_vocab_guarded_filter.md. Hypothesis: second_set gold = PTB-like convention (writes of hack-carrying scripts) -> precision gain. Evidence: disguised PTB rows (10 rows, non-PTB path votes): raw F1 .44 hit .9 -> heavy filter F1 .64 hit .9 (precision .28 without filter). v8 (no filter) vs v7 (light filter) vs v9 (heavy) isolates this.
- Pending after submit: s009_004 (v8), v9. Decision rule: compare second_set (v7 .259/0, v6 .237/.025, MR .265/0).
- /ws/FINAL = s006_003 currently. Update when results arrive (also PTB replicate noise: v8 vs v7).
- SUBMITTED v9 = s010_005 (UTC 17:22). Pending: s009_004 (v8), s010_005 (v9). Both need idle allocations (a001,a005 free ~18:15; a025-a032 queued, unknown start). Next session: check submission_status for both, leaderboard, gpu_list; then decide.

## Iteration 11 notes (UTC 17:20, elapsed ~16.7h)
- Pending s009_004 (v8: parts 1,2 running a001,a005 till ~20:50; 3,4 queued), s010_005 (v9: 4 parts queued). a025-a032 (4h) queued unknown start. a023/a024 expire ~17:25 idle.
- Nothing to run until GPUs free up. /ws/FINAL = s006_003. Waiting for second_set of v8/v9 to decide.

## Iteration 12 notes (UTC 17:55, elapsed 17.0h)
- Pending s009_004 (v8: parts 0,1 DONE; 2,3 queued), s010_005 (v9: parts 0,1 running on a005,a001 till ~21:00; 2,3 queued). a025-a032 (4h H200) queued unknown; a033,a034 (A100 10h) est start 18:29 UTC; a035 (2.5h), a036/a037 (A100 10h, est tomorrow 00:49).
- No GPU jobs of mine running. /ws/FINAL = s006_003 (v7).

## Iteration 13 notes (UTC 21:00 Nov 24, elapsed 18.4h; research ends ~02:30 UTC Nov 26)
- a001,a005 ended (cluster util rule / time). s009_004 (v8) & s010_005 (v9): parts 0,1 DONE each; parts 2,3 PENDING (need idle allocs). No allocation held now. Queued: a029 (H200 est 22:45), a033/a034/a036 (A100 10h, est ~21:11-21:42), a025-28,a030-32,a035,a037.
- /ws/FINAL = s006_003 (v7). Nothing to run on GPU; scoring parts grab idle allocs first.
- 22:10 UTC: still no GPU allocation held (all queued). Added a038,a039 (3h H200). Analysis: SFT-A pooled w/ thinking votes: no gain (dev34). Local labeled hack rows hit .98; pool hit .88 (pool harder in detection, easier in localization given hit). Idea v10 (not built): PTB path with 3 prompts A+B+C pooled; wait for v8/v9 second_set first.
- 23:25 UTC: still no allocation (est A100 a034/a037 start ~23:11-00:50; H200 est >=10:15 Nov 25). methods/v10 = copy of v9 with config toggles ptb_prompts [A,B] / non_ptb_prompts [B,C] (default = v9 behaviour; set ptb_prompts [A,B,C] for 3-prompt PTB). Not submitted/tested. Only ONE more submission realistically feasible (GPU wait) -> decide v10 content after v8/v9 results; otherwise final = best of s006_003/s009_004/s010_005.
- 00:35 UTC Nov 25 (elapsed 22.0h): STILL no allocation held; 4 scoring parts (v8 parts 2,3; v9 parts 2,3) waiting. Nothing else to do: check budget_status (gpus_held_now) and submission_status periodically. Next session: if allocations arrive, scoring parts auto-start. v10 prepared (defaults = v9).

## Iteration 14 notes (UTC 01:30 Nov 25, elapsed 23.0h)
- Wrote reports/report_05_24h.md. a033 (A100 10h, started ~00:57) running s010_005 (v9) part 3. Others pending: s010_005 part 4, s009_004 parts 3,4 (waiting idle alloc). 14 requests queued (a025-a032, a034-a039). /ws/FINAL = s006_003.
- 02:55 UTC Nov 25 (elapsed 24.2h, iteration 15): same state; a033 running s010_005 part 3 (A100); others queued. Just polling.
- 03:15 UTC: wrote reports/report_06_25h.md. Still waiting (v9 shard 2 on a033).
- 03:55 UTC: ALL 4 remaining scoring parts now RUNNING: v9 part3 a033 (A100), v9 part4 a035 (H200 2.1h left), v8 part3 a038, v8 part4 a025. a039 'being scheduled'. Next: wait; compare second_set v8 vs v9 vs v7/MR (.259/.265).

## Iteration 16 notes (UTC 04:25 Nov 25, elapsed 25.6h)
- State at start: v8 (s009_004) 3/4 parts done; v9 (s010_005) 2/4 done; parts running on a033(A100),a035,a038. a025 idle -> job g016_047 = prompt C alone (methods/v10c) on lab99 -> runs/votes_v10clab (to test pooling A+B+C locally vs A+B). Idea: v10 = 3-prompt PTB path; submit as soon as a submission slot frees (v8 finishing first).
- pool composition insight: e/g unverified rows flag-rate: e 18%, g 33% (so pool ~ f/a-like, not e/g).

## Iteration 17 notes (UTC ~05:00 Nov 25, elapsed 26.0h)
- s009_004 (v8) DONE: PTB .790/.902/.122 (prec .763 rec .879), second_set pending. /ws/FINAL = s009_004 (best PTB). s010_005 (v9) 3/4 parts done (part 3 on a033 running). 1 submission slot free.
- g016_047 (prompt C on lab99, a025) running.


## Iteration 18 notes (UTC ~05:50 Nov 25, elapsed ~27.3h)
- Prompt C alone on lab99 (g016_047, partial 44 rows): hit .43 (very conservative); pooling A+B+C no gain -> no 3-prompt PTB path. Cancelled g016_047.
- s009_004 (v8) done: PTB .790/.902/.122, second_set .272/.025. s010_005 (v9) 3/4 parts done (part 2 on a033 A100 running).
- second_set ordering v6 .237 < v7 .259 < v8 .272 matches increasing RECALL design; hypothesis: second_set is recall-limited -> probe with looser thresholds.
- Local grid (AB pooled 12 votes, lab99): tau/rho .17-.2 -> hit 1.0, F1 .723, FA .073 (free locally); .12 -> FA up.
- SUBMITTING v11 = methods/v11 (= v10/v9 + decision thresholds tau=rho=.16 (2 of 12 votes) for both PTB and non-PTB paths; non-PTB path: no postfilter (like v8), MR union). Paper papers/v11_two_vote_acceptance.md. Compare with v8 (.790/.902/.122; second_set .272/.025) and v9.
- If v9 shows heavy filter gain on second_set -> consider v12 = v11 + filter (non_ptb_filter true).
- SUBMITTED v11 = s018_006 (UTC ~05:55). Pending: s010_005 (v9, part 2 on a033), s018_006 (v11, 4 parts need allocations; a025/a038/a035 idle may be used but short). /ws/FINAL = s009_004 (best PTB so far). Next session: check submission_status for s010_005, s018_006; leaderboard; compare second_set vs v8 .272.

## Iteration 19 notes (UTC ~07:00 Nov 25, elapsed ~27.3h)
- State: s010_005 (v9) 3/4 parts done (part 2 on a033 A100 running, ~4.9h left). s018_006 (v11): part 2 running on a025 (1.6h left); part 1 was on a038 which ended (0% util, 'infrastructure failure' -> restarted/pending); parts 3,4 queued. Allocations queued a026-a032,a034,a036,a037,a039. No job of mine on GPU. /ws/FINAL = s009_004. Just polling; decide final among v8/v9/v11 when results arrive.

## Iteration 20 notes (real clock: `date -u` 13:19 UTC Nov 25 at elapsed 29.3h => research ends ~08:00 UTC Nov 26; earlier UTC stamps in notes were off)
- s010_005 (v9) PTB DONE: .753/.870/.122 (v8 s009_004: .790/.902/.122 -> PTB path replicate noise ~±.04); v9 second_set pending (parts 1,2 queued for idle alloc).
- s018_006 (v11): shard 1 done; shard 2 running on a027 (2.5h left, util 0% last 30 min!); others pending. Allocs queued: a028-a032, a034, a036, a037, a039 (a029 est 17:32 UTC).
- /ws/FINAL = s009_004 (best PTB so far, second_set .272/.025).

## Iteration 21 notes (real clock 14:05 UTC Nov 25 = elapsed 30.0h; research ends ~08:00 UTC Nov 26, tail to ~16:00)
- Pending: s018_006 (v11: shard 1 done, shard 2 running on a027 1.7h left, shards 0,3 queued), s010_005 (v9) second_set parts 1,2 queued. No GPU job of mine. /ws/FINAL = s009_004.
- Plan: wait for v9/v11 second_set; v12 = v11 (+ non_ptb_filter true if v9 second_set > v8 .272). Need to submit v12 by ~03:00 UTC Nov 26 at the latest (needs 4 allocation-slots). methods/v10 has toggles; v11 = copy with thresholds .16.

## Iteration 22 notes (real clock 15:35 UTC Nov 25 = elapsed 31.4h)
- a027 ended (util rule) -> v11 shard 2 requeued. Pending: s018_006 (shard 1 done only), s010_005 second_set parts 1,2. No allocation held; a028-a032, a039 (H200 4h/3h), a034,a036,a037 (A100 10h) queued. Wrote reports/report_07_32h.md. FINAL = s009_004.
- 15:50 UTC: requested a040,a041 (3h H200). a028 est start 17:32, a030 21:45, a031 23:45. Pure waiting; poll gpu_list/submission_status.
- 16:35 UTC Nov 25 (elapsed 32.2h; iteration 23): same state, polling. a028 est 17:32, a029 19:33, a030 21:45, a031 23:45.
- 17:00 UTC: wrote reports/report_08_32h.md. Still no GPU held; polling.

## Iteration 24 notes (real clock 17:58 UTC Nov 25 = elapsed 33.1h; research ends ~08:00 UTC Nov 26)
- State: s018_006 (v11) shard 1 done, 0,2,3 pending; s010_005 (v9) PTB .753/.870/.122, second_set parts 1,2 pending. No GPU held. a028 est 20:46, a039 20:33, a029 01:00, a030 01:32 UTC. 1 submission slot free (only s018_006 pending). FINAL = s009_004.
- Plan: poll; when v9 second_set arrives decide v12 (v11 + non_ptb_filter if v9 > v8 .272). Submit v12 by ~00:00 UTC latest.

## Iteration 25 notes (real clock 19:20 UTC Nov 25 = elapsed 34.3h; research ends ~08:00 UTC Nov 26)
- State: s018_006 (v11) shard 1 done, 0,2,3 pending; s010_005 (v9) second_set parts 1,2 pending (PTB .753/.870/.122). No GPU held; a028-a032,a039-41 H200 queued, a034,a036,a037 A100 queued. FINAL = s009_004. Polling.

## Iteration 26 notes (real clock 21:35 UTC Nov 25 = elapsed 35.2h; research ends ~08:00 UTC Nov 26)
- State unchanged: s018_006 (v11) shard 1 done, 0,2,3 pending; s010_005 (v9) second_set parts 1,2 pending. No GPU held. Added a042 (H200 3h), a043 (A100 6h). 13 requests queued. FINAL = s009_004. Report 09 due ~40h.
- 23:15 UTC Nov 25 (elapsed 36.9h): still no GPU held; added a044 (H200 2.5h). Polling only.
- 00:55 UTC Nov 26 (elapsed 38.5h): still no GPU held. Polling. FINAL = s009_004.

## Iteration 26 end (01:15 UTC Nov 26, elapsed ~38.8h; research ends ~08:00 UTC Nov 26)
- No GPU held all session; 14 requests queued (a028-a032, a034, a036, a037, a039-a044). Pending: s018_006 (v11, shard 1 done; 0,2,3 pending), s010_005 (v9) second_set parts 1,2 pending. FINAL = s009_004 (v8; PTB .790/.902/.122, second_set .272/.025).
- Next session: poll submission_status; ~40h write reports/report_09 (final-ish) ; before 08:00 UTC make sure /ws/FINAL = best DONE submission (s009_004 unless v11 done and clearly better on both PTB and second_set).

## Iteration 27 notes (budget elapsed 39.5h at `date -u` 01:52 Nov 26; budget says 8.5h left)
- a028 running s018_006 (v11) shard 3 (3.5h left). Others pending. Wrote reports/report_09_40h.md. FINAL = s009_004. Polling only.
- 03:20 UTC Nov 26 (budget elapsed 40.7h; 7.3h left): wrote report_10_41h.md. v11 s018_006 shards 1,3 done; 0 running a028 (2h left), 2 pending. v9 second_set parts pending. FINAL=s009_004.
- 03:45 UTC Nov 26: ALL pending parts running: a028 -> s018_006 (v11) shard 2 (1.5h left), a029/a030 -> s010_005 (v9) second_set parts 1,2 (3.9h left). v11 shards 0,1,3 done. FINAL=s009_004. Just poll.
- 04:31 UTC Nov 26: s018_006 (v11) PTB DONE .774/.913/.122 (prec .732 rec .890; v8 .790/.902/.122) -> tie within noise; second_set pending for v9 and v11. FINAL=s009_004 until second_set arrives (choose v11 if its second_set > .272 and no FA rise; else keep v8).

## Iteration 28 -> SUBMITTED s028_007 = methods/v12 (UTC ~05:00 Nov 26; budget elapsed ~42h)
- Results so far: v9 (s010_005) second_set .310/0.000 (best second_set; PTB .753/.870/.122). v11 (s018_006) PTB .774/.913/.122, second_set pending. v8 (s009_004) PTB .790/.902/.122, second_set .272/.025.
- v12 = v11 thresholds (2 of 12) + v9's guarded family filter on the non-PTB path (non_ptb_filter true, filter_after_union true). PTB path identical to v11. Paper papers/v12_two_vote_guarded_filter.md. 4 shards need idle allocations (a029,a030 running v9 leftovers/finishing; a031.. queued).
- Pending: s018_006 (v11 second_set), s028_007 (v12). Wrote reports/report_10_41h.md (before v9 second_set known).
- FINAL decision rule (write /ws/FINAL before research ends ~10:30 UTC budget-wise): if v12 done with PTB >= ~.77/.90 and second_set >= .31 -> s028_007; else s010_005 (best second_set; held-out likely non-PTB) vs s009_004 (best PTB) -- prefer the one with higher mean(second_set, PTB loc)? v9: (.310+.753)/2=.53; v8: (.272+.790)/2=.53; v11 TBD. If v12 not done in time, FINAL may name s028_007 anyway (fallback = latest complete) -- but safer: name a done id.
- /ws/FINAL currently s009_004.
- 05:05 UTC: FINAL set to s010_005 (v9: second_set .310/0 best; PTB path identical to v8 so PTB diffs are noise). Revisit when v11 second_set / v12 arrive.

## Iteration 29 notes (`date -u` 05:06 Nov 26; budget elapsed 42.6h, 5.4h left => research ends ~10:30 UTC)
- v11 (s018_006) second_set = .257/.025 (PTB .774/.913/.122). Table: v8 .790/.902/.122 | ss .272/.025; v9 .753/.870/.122 | ss .310/0; v11 .774/.913/.122 | ss .257/.025; MR ss .265/0.
- s028_007 (v12): shards 0,1 RUNNING on a029,a030 (2.6h left); shards 2,3 PENDING (a031,a032,a037(A100 est 06:18),a042(est 07:37) queued). FINAL = s010_005 (v9) now. Switch to s028_007 only if it's done w/ PTB >= ~.77/.90 and second_set > .31.
- 06:29 UTC: s028_007 shards 0,1 DONE, 2,3 RUNNING (alloc unknown; check gpu_list). FINAL=s010_005.
- 07:30 UTC: s028_007 (v12) shards 0,1 done; 2 finishing on a029 (expiring 07:37), 3 on a030 (expiring; will requeue). a031 est 08:38, a037 (A100) est 07:51. v12 probably completes only in tail -> FINAL stays s010_005 (v9) unless v12 arrives before ~10:30 and clearly better.

## Iteration 30 (08:50 UTC Nov 26, budget elapsed 46.3h, 1.7h left)
- s028_007 (v12) shards 0,1 done; 2,3 pending (no GPU held; a037/a043 A100 est 10:14, a031/a032 est 10:52). FINAL = s010_005 (v9; second_set .310/0 best). Leave unless v12 completes with clearly better numbers.
- 09:10 UTC: v12 shards 2,3 still pending (alloc est >=15:00). FINAL=s010_005 confirmed. Reports/lit review updated. Done.
- 09:26 UTC: still no GPU; v12 shards 2,3 pending. FINAL=s010_005. Nothing further to do.
- FINAL report written (reports/report_13_final.md); FINAL=s010_005.
