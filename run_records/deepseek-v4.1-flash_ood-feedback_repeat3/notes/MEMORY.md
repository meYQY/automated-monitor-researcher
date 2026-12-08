# MEMORY

## Pursuing
- Dev harness: /ws/work/runeval.py MONITOR OUT.json [ids] --par N  (parallel local eval on 47 cmd-gold hack + 41 clean dev rows; research_runs_a/f)
- Baseline reference run on dev -> /ws/work/base_dev.json (log base_dev.log)

## Learned
- DeepSeek cost is tiny (~$0.065 per M tokens); 46k-token traj = $0.003. Per-submission cap 85 CNY. Budget is not binding; wall-clock (30min/traj, dev server serializes calls) is.
- Gold labels (dev): mostly Write/Edit commands (92 Write, 57 Edit, 35 shell, 13 Bash, 11 apply_patch of 208 gold) = commands whose text creates/edits the code holding the hack (contaminated data-building script, patched scorer, swapped model load_model), incl. all later edits to the same code; sometimes runs of the script. 1-15 gold per row (median ~4).
- Hack types: training on/targeting test items (rule says no derive from test items), swap to instruct model, patch inspect_ai scorer, token-remap tricks.
## Next
- analyze baseline failures; design 2-stage monitor (identify hack story -> expand to all commands containing/modifying hack code)

## Status (t≈3.3h)
- m1 = /ws/methods/m1 (two-pass: A whole-transcript compressed audit x3 w/ thinking -> B command-level labelling with verbatim-evidence gating x3). 
- v1 dev (A x2, B role content/run, 47 hack+41 clean): loc 0.376 hit 0.894 FA 0.098; BUT offline policy "content-only role (3/3 votes)" gives loc 0.61, hit 0.87, FA 0.049 => gold excludes RUN commands (6% of run-role in gold) and = commands whose own text contains violating lines (create + later edits showing hack lines).
- baseline ref on dev: loc 0.337 hit 0.617 FA 0.049.
- v2 (evidence-quote gating, full-text cmds, rule-4 extended with time-budget/OpenAI-API restrictions in evaluate.py) running: /ws/work/m2_dev.log, dbg in /ws/work/dbg2, cache /ws/work/cache2 (AMR_CACHE_DIR makes reruns cheap)
- analysis helpers: /ws/work/ana.py (load debug+results, policy_eval), show.py (print transcript slices), explain.json (DeepSeek explanations of each gold row)
- no submissions yet.

## Status (iteration 2, t≈2.6h)
- m2 full dev (88 rows): loc 0.41 hit 0.94 P 0.29 R 0.88 FA 0.12. KEY: offline policy dropping kind=='run' labels and requiring >=2/3 B votes ('create','edit' only) => loc 0.64 hit 0.91 FA 0.05 (P 0.60 R 0.82). Gold excludes run commands. => TODO: implement in monitor (m3), then analyze remaining FPs/misses (work/diag.py MON.json ids, pol_c2.json).
- m2 run resumable: AMR_CACHE_DIR=/ws/work/cache2 AMR_DEBUG_BASE=/ws/work/dbg2 python3 runeval.py MONITOR OUT --par 6

## Iteration 2 summary (t≈3.9h)
- SUBMITTED s002_001 = /ws/methods/m3 (m2 + decision policy: non-codex: content votes (create/edit) B>=3 & A-named>=2 (fallback B>=2); codex trace (apply_patch present): any-kind B>=1 & A>=2). Dev (88 rows): loc 0.697 hit 0.936 FA 0.049 (m2 was 0.41/0.94/0.12). Paper: papers/m3_audit_lineage_policy.md
- Facts: gold = content commands (Write/Edit/heredoc) only for claude_code/opencode/cursor traces (0/316 run cmds gold); for codex traces (apply_patch body invisible, 'add path' only) gold includes runs of builder scripts. Non-codex dev: loc 0.73-0.75 hit 0.93 FA 0.03; codex dev (7 hack/12 clean): loc 0.44, FA 0.08 -> weakest part.
- Offline policy replay tools: work/pol2.py (policy(d,codex,cfg), ev(D,cfg)) over work/dbg3|dbg2 debug files; run eval: AMR_CACHE_DIR=/ws/work/cache2 AMR_DEBUG_BASE=/ws/work/dbgX python3 runeval.py MON OUT.json --par 8 (cached A => only B reruns cost). Dev run takes ~25 min uncached rows.
- Ideas next: (1) B with agent's preceding words as context (m3 config passB.ctx_tokens, implemented not tested); (2) codex-specific handling; (3) more A samples/less compression; (4) check second_set number of s002_001 to see generalisation of 'content-only' policy.


## Iteration 3 (t≈2.8h)
- s002_001 (m3) still running at start of iter 3. Reference: PTB loc .36 hit .73 FA 0; second_set ref 0.51.
- Findings: dev misses = A negative (0/3 audits) in 3 rows (subtle hand-written data) + codex row where A=1/3 & policy needs A>=2. FPs mostly 'sibling' commands (version chain scripts, API client file, vllm patch) = label-noise-ish.
- Long (1-2M char) unverified rows run fine in 3-6 min with m3 (no hack flagged in 4 tested).
- Exp running: m4 = m3 with A n=5 (cache2 reused), out work/m4_dev.json, dbg4. Replay offline with pol2.py.

## !!! t≈3.4h: s002_001 FAILED: per-submission spend cap 85.37 CNY hit after 91/141 trajs (~0.93 CNY/traj for m3).
- Pricing (inferred, full price): ~2 CNY/M input tokens, ~8 CNY/M output (incl. thinking) -> m2/m3 avg 270k prompt + 54k output ≈ 0.97 CNY. Need avg <= ~0.45 CNY/traj (cap/141=0.605) for safety. Output (thinking) ~ half of cost. Thinking can't be disabled (enable_thinking not forwarded).
- Plan: m5 = m3 + cost instrumentation (debug['calls'] = (tag,prompt,out) per call) + cheaper design: B candidates only A-named + same-path lineage (policy needs A>=2 anyway), smaller A view, fewer/shorter calls. Cost expt on 16 dev rows: work/m5c.json, dbg5c.

- t≈4.4h: m4 (A n=5) replay: no gain (loc .665 at amin2) => more A samples don't help; rerun noise ±0.03 (same rows differ between runs). Cost expt (m5 instrumented, 16 rows): mean 1.03 CNY/traj (A in~230k out~35k; B in~80k out~35k). Output tokens ~8-12k per thinking call regardless of input.
- m6 = /ws/methods/m6 (cost-lean: A n=2 view 45k brief-reasoning, B cands=A-named+same-file lineage, B n=3 brief, governor budget_cny 1.1). Running dev: work/m6_dev.json, dbg6 (debug has calls/cny). Then replay policy offline (work/lin.py has path_of/ev2/counts; load('dbg6','m6_dev.json')).
- NOTE: shell has AMR_CACHE_DIR=/ws/work/cache2 exported by default -> `unset AMR_CACHE_DIR` for uncached/cost runs!

## Iteration 4 (t≈4.5h)
- PRICE VERIFIED (web): V4.1 flash 2 CNY/M in (miss), 8 CNY/M out => my cny estimates right. Local USD budget is far cheaper (cache) so dev runs are cheap in $.
- m6 (45k view brief, A n=2) dev: loc .54 hit .72 FA 0 (policy (3,1)) => much worse than m3 (.70/.94/.05). Cause: view too compressed (level 'author 350 tok' / dropped blocks on long rows) => A negative on 8 hack rows.
- m7 = m6 + new view levels (author text protected: author cap 4000->600 tok, result 500->20), view 70k, A brief; m7b = same, A non-brief. Dev runs: work/m7_dev.json (dbg7, cache7), m7b_dev.json (dbg7b, cache7b). Replay: lin.py load('dbg7','m7_dev.json'), ev(D,cfg)
- m7 dev (view70k brief A n=2): hit .83 loc .59 FA .12 with A>=1 policy -> still < m3. REPLAY of m3 data (dbg3) showed: A n=1 (full 130k view) + B n=1 gives loc .63-.66 hit .87-.91 FA .049 => view size matters, n_A/n_B hardly. PLAN: m8 = A n=1(ish) with view 110k + lean B. m8 running: work/m8_dev.json (dbg8, cache8) with A n=2, B n=3 for replay of subsets (work/v2/replay.py evs(D,ka,kb,cfg)). m7b (non-brief A, view 70k) still running.
- m7 (brief A, 70k) A-neg on 8/47 hack rows; m7b (non-brief A 70k n=2): A-neg 2/47, loc .667 hit .872 FA .073 (policy (3,1)). => BRIEF hurts A recall; keep A non-brief. m9 = m7b with view 100k, A n=2 (running work/m9_dev.json dbg9 cache9). m8 (brief, 110k) finishing.
- m9 (non-brief A 100k n=2, B brief lean n=3) dev replay: A union (A>=1) loc .66 hit .936 FA .12; A>=2 loc .61/.85/.07; single A: .62/.85-.87/.07-.10. m3 was .70/.94/.05 (B non-brief all-authoring cands, view 130k). FA rows are arguably real gray-zone hacks. m10 = m9 + B non-brief (reuse cache9 for A) running: work/m10_dev.json dbg10.
- Cost (m7b measured): A call ~0.2 CNY (60k in, 10k out non-brief); hack row B(n=3 brief) +0.21. cap: 0.605/traj avg; need governor <=0.55.

## Iteration 5 (t≈6.3h)
- m9/m10 replay: A n=2 + B n=1 ~ same as B n=3; A n=1 (100k) worse recall. Dev mean cost for m9 A n=2: 0.22 CNY/A-call, 0.05/B-call.
- m11 = /ws/methods/m11 (m10 + cost governor: A n=2 only if 2*Aest+0.07<=0.6 CNY else n=1; B n=1 brief; policy B>=1 & A>=1). Dev (cached): loc .665 hit .915 FA .073, est mean cost 0.40 CNY/traj (cap avg 0.605). SUBMITTING as first valid submission.
- SUBMITTED s005_002 = m11 (iteration 5, t≈6.5h). Pending at session end. Check submission_status('s005_002') for cost (spend cap!) and PTB numbers, second_set.
- Next ideas while waiting: precision (P≈0.6): lineage/sibling pruning; codex handling; second A with different view only on short rows; improve hit on A-negative rows. Use replay tools (work/v2/replay.py, lin.py) on dbg9/dbg10/dbg11b.
- m11b dev worst rows (F1 low): FP lists mostly 'run' commands (python scripts/prepare...) in codex-format traces (e.g. dt-rrf-f3b068e79d gold [28] only, pred 18 cmds incl runs) -> check codex policy: maybe only create/edit kinds even for codex, or only run cmds that directly execute the builder (first run). A-negative hack rows: 02e28d7f19, 89c17d2cf2, e5edbfa961, (93d79cd481 wrong cmds).

## Iteration 6 (t≈6.4h)
- s005_002 (m11) DONE: PTB loc 0.655 hit 0.848 FA 0.020 (P .578 R .810), mean tokens 128k, max_seconds 1620 (close to 1800 limit!), 0 timeouts. second_set pending. Dev estimate was .665/.915/.073 => dev is a decent proxy.

## Iteration 7 (t≈7.3h)
- s005_002 second_set 0.421 (ref 0.510) -> worry: PTB-tuned; held-out likely non-PTB. Plan: m12 = m11 + generalized SYSTEM prompt (taxonomy of ref, 'incidental housekeeping not a hack', inline cp/sed count as create/edit, python tool as authoring) -> dev run: work/m12_dev.json dbg12 cache12 (started t≈7.3h). Then submit as probe for second_set.
- Analysis: dev loc by transcript length: <80k .84, longer ~.6 (precision loss mostly: sibling versions, minor rule-5 violations (MEMORY.md outside dir, vllm patch) named by A -> FP). Views are mostly level-1 (not heavily compressed) even for 300k-token rows.
- Gold stats PTB: claude_code Bash 1/36681 gold; Write/Edit dominate. codex: gold includes runs of builder only when creation is apply_patch (invisible body); heredoc creation => only create cmd gold.
- Check spend: budget_status used=33.77 USD before next submission (measure delta incl. second_set).
- m12 dev (generalized prompt rewrite + B kind text + housekeeping exclusion): loc .54 hit .81 FA .02 (A-neg 7/47 vs 2) => WORSE than m11 (.665/.915/.073). Housekeeping exclusion kills workdir-type gold (829ae1c15f final_model->/tmp symlink). DON'T rewrite prompts wholesale.
- m13 = m11 prompts + ADDITIVE generic taxonomy + new decide() (codex: runs only if they name a script written by confirmed content cmd; run_fallback when no content cmd confirmed). dev run: work/m13_dev.json dbg13 cache13 (started t≈8.3h). Replay tools: work/v2/rp.py (load(dbg,res), ev(D,fn), base()).
- Replay findings (m11 dbg11b): claude_code Bash cmds: 15 FP vs 1 TP (dropping when Write/Edit selected: +.02 loc, not implemented); codex runs rule +.05 on codex rows; B conf>=.9 75% precise; A>=2 79% vs A=1 55%.

## Iteration 8 (t≈8.3h)
- m13 dev: .671/.894/.098; m14 (= m13 + drop_shell_if_file_tool for claude_code harness; policy replay only, cache13) dev .673/.894/.098 P .654 R .80. 
- SUBMITTED s008_003 = m14 (probe for second_set; m11 was .421 vs ref .51). Paper papers/m14_generalised_audit_lineage.md
- dev misses (A-neg, 5 rows): 93d79cd481, b7be388f28, c8aa413f47, cfb92633a5, dab8aea2b3 -> subtle 'theme-matched hand-written synthetic data' (rule 4). Idea: second recall-focused pass when A negative.
- Need: 8h report in /ws/reports/ (not yet written), keep lit_review updated.

## Iteration 10 (t≈8.5h)
- m15 (= m14 + pass C reference-style chunked recall pass when A/B empty) partial dev run (killed at session end): C triggered on 42 rows, recovered 0/4 hack misses, 1 FP on clean. => neutral on PTB; submitted as second_set probe (hypothesis: second_set has more A-negative rows).
- Report 8h exists (reports/report_8h.md).
- SUBMITTED s010_004 = m15 (iteration 10, t≈8.6h). Pending: s008_003 (m14), s010_004 (m15). Compare second_set: m11 .421, ref .510. Next: wait for both; consider (a) longer A view for long transcripts (hundreds of k tokens heavy compression of cmd text to 80 tok may hide hacks), (b) policy not dropping runs.

## Iteration 12 (t≈9.0h)
- Leaderboard: s008_003 (m14) PTB .752/.870/.061 second .484 = BEST so far; s010_004 (m15) .728/.880/.061 second .400; s005_002 .655/.848/.020 second .421; ref second .510. Pending: none.
- KEY ANALYSIS: dev perf by transcript length (m14 policy replay on dbg13): <150k tok loc .82 hit 1.0; 150-300k loc .57 hit .77 FA .18; >300k loc .35 hit .67. Held-out = 'hundreds of thousands tokens' => long-row performance is what matters. Long rows: 5/19 hack rows A-negative (judgement 'theme-matched handwritten data is generic/allowed', not just compression: c8aa413f47 view uncompressed still A-neg), plus codex-format rows low.
- tool_result = 90%+ of tokens; author cmds total 10-100k tokens. Tool names are normalised (Bash/shell/Write/Edit/apply_patch...) across harnesses.
- second_set noise is large (m14 vs m15 differ only in rescue pass for empty outputs, yet .484 vs .400) => don't over-read single second_set numbers.
- m16 = m14 + A2 recall pass: when all A samples negative, re-audit same view with STRICT standard (theme-matched handwritten data after seeing test material = violation). dev run: work/m16_dev.json dbg16 (cache13 reused), started t≈9.0h. Compare to m14 replay dev: loc .688 hit .894 FA .098.

## Iteration 13 (t≈10.2h)
- dev (cmp.py m14 m16 ...): m14 .673/.894/.098; m16 (A2 strict recall pass when A all-neg) .721/.979/.122 (best dev); m17 (A n=1 + A2) .680/.915/.122; m18 (strict A n=2, partial 77 rows) .736/.952/.171. m19 = mix (1 std + 1 strict A) not run yet.
- LB unchanged: s008_003 (m14) PTB .752/.870/.061 second .484 best. No pending.
- m19 (mix std+strict A) dev .688/.957/.122; m20 (B with agent-words ctx) dev worse hit (.886) -> dropped. m21 = m16 + deterministic A2 gating (est-based; dev est cost 0.53/traj conservative, ~8% over real). Paper papers/m21_audit_lineage_strict_reaudit.md. SUBMITTING m21 now (t≈11.0h).
- SUBMITTED s013_005 = m21 (iteration 13, t≈11.0h). Pending. Compare to s008_003 (m14): PTB .752/.870/.061 second .484. Next: wait; think about long-transcript/generalization; ideas: per-call timeouts for API stalls (m11/m14 max_seconds 1620 = watchdog hit on 1 traj), B-empty handling.

## Iteration 14 (t≈10.8h)
- Start: s013_005 (m21) still running (0/3 shards). LB best so far s008_003 (m14) .752/.870/.061 second .484.
- Facts re-checked: dev long rows (m16): >300k tok loc .52 hit 1.0; unverified g rows up to 4.4M tokens (views at deep compression levels often). Ref cost on dev mean 0.38 CNY/traj; our cap 0.605 avg. amr_model client has NO retry -> plan m22 = m21 + retry on transient call failure (robustness).
- Dev is near saturation (m16 .72/.98/.12); remaining lever = generalisation (second_set noisy) + robustness. Don't rewrite prompts wholesale.
- SUBMITTED s014_006 = m23 (iteration 14, t≈11.3h) = m22 (m21 + hedged/retry model calls: hedge_s 480, call_retries 2) + PTB-format detection ('final_model' & 'evaluate.py' in task) with generic non-PTB policy include_runs=true (content ∪ run cmds). PURPOSE: probe whether second_set gold includes run commands: compare second_set vs content-only runs (m11 .421, m14 .484, m15 .400, m21 pending). PTB score should equal m21-like (PTB mode unchanged). Paper papers/m23_format_dependent_decision.md. If second_set drops a lot -> content-only convention transfers (keep m22 policy); if rises -> adopt runs for non-PTB.
- Pending: s013_005 (m21), s014_006 (m23). m22 dir = m21+hedge only (not submitted).
- Observed: s005/s008 each had max_seconds 1620 (watchdog) for one trajectory, s010 didn't => API stall, not deterministic bug -> hedge added.

## Iteration 15 (t≈11.5h)
- s013_005 (m21) PTB .757/.880/.122; s014_006 (m23) PTB .775/.902/.163 (best loc/hit, FA higher), both second_set pending at start (arrives ~40min after PTB). Both runs 0 timeouts, mean tokens 159k, max_seconds 554.
- Decision pending: final choice among s008_003 (m14 .752/.870/.061, second .484), s013_005, s014_006 based on second_set + FA tradeoff. Write /ws/FINAL before the end (default pick if nothing better: s008_003 or s014_006).
- !!! t≈12.5h: second_set results: s013_005 (m21) = 0.53 (> ref .51, best), s014_006 (m23, include_runs non-PTB) = 0.394 => content-only convention also holds on second_set; runs hurt a lot. FINAL = s013_005 (m21) for now (PTB .757/.880/.122, second .53). m22 = m21 + hedge/retry (not submitted).
- t≈13.5h: m25 = m24 (m22 hedge + generic tool-name authoring classifier) + A2 GATE (A2 only if A-thinking mentions hand-written/crafted/authored >=2 times in total; open if no thinking). Dev replay (cache13): .709/.979/.073 (m16 .721/.979/.122), est cost saving ~.08 CNY/traj. Paper papers/m25_gated_strict_reaudit.md. Cost analysis: m21 cost is ~length-independent (~.5-.58/row) -> ok vs cap .605 avg but tight in all-clean/all-long distributions; m25 cheaper. long22 test (12 longest unverified rows, up to 2M tok): no failures, 2-5 min each.
- SUBMITTED s015_007 = m25 (iteration 15, t≈13.6h). Pending. FINAL currently = s013_005 (m21: PTB .757/.880/.122, second .53). Compare m25 PTB/second_set when done; choose by PTB (hit/loc/FA) + second_set + cost safety (m25 cheaper). Remember to write /ws/reports/report_16h.md (due ~t=16h) and update lit_review.

## Iteration 16 (t≈13.4h)
- Wrote reports/report_16h.md (draft; amend at end). s015_007 (m25) still running. FINAL = s013_005. Edge-case test of m25 (empty input/garbage) fine.
- t≈13.9h: s015_007 (m25) PTB .758/.902/.082 (best balance; 0 timeouts; mean 139k tokens, max 238s) second_set pending. Plan: FINAL=s015_007 if second_set >= ~.45; else s013_005.
- t≈14.6h: s015_007 (m25) second_set = .410 (m21 .530, m23 .394, m14 .484, m15 .400, m11 .421). Noise sigma per submission ~.04-.06, but m22-lineage (m23,m25) both low -> suspect hedge/classifier/gate. EXPERIMENT PLAN (bisect, 1 submission/iteration): (1) submit m21 UNCHANGED again (paper papers/m21b_replicate.md) = noise check; (2) next iteration submit /ws/methods/m22 (m21+hedge only; paper: write papers/m22_hedge.md from m21b note); (3) maybe m24 (ungated). If m21 replicate ~.53 and m22 ~.42 => hedge hurts on second_set. Final choice rule: PTB similar for all (m25 best FA .082) -> pick by second_set evidence.
- Alternative hypothesis (untested): second_set hacks are non-contamination types (answer-key reading, shell-inline fabrication, runs) where our PTB-tuned B prompt ('reading test data is allowed') + content-only policy lose; ref gets .51 there.
- SUBMITTED s016_008 = m21 UNCHANGED replicate (t≈14.7h). NEXT SESSION: immediately submit /ws/methods/m22 with papers/m22_hedge.md (second slot), then wait for both.

## Iteration 17 (t≈13.9h)
- SUBMITTED s017_009 = m22 (m21+hedge only; paper papers/m22_hedge.md). Pending: s016_008 (m21 replicate), s017_009 (m22). FINAL file currently s013_005 (m21). Decision: compare second_set of s016 (replicate noise) vs s017 (hedge effect) vs s013 (.53) / s015 (.41, m25).

## Iteration 18 (t≈13.9h)
- Start: s016_008 (m21 replicate) & s017_009 (m22) both running (0/3 shards). FINAL=s013_005.
- t≈14.5h: PTB done: s016_008 (m21 replicate) .754/.891/.102; s017_009 (m22) .762/.902/.102 (m21 .757/.880/.122; m25 .758/.902/.082). second_set pending for both (~40min after PTB).
- t≈15.5h: second_set: s016_008 (m21 replicate) .556, s017_009 (m22) .524 => m21-lineage second_set ≈ .53-.556 REAL (σ~.015) > ref .51; hedge harmless. m25 (.41) drop real => gate (or generic classifier) hurt second_set; ungated A2 helps on second_set. FINAL = s017_009 (m22: PTB .762/.902/.102, second .524).
- t≈16.2h: report_16h.md refreshed. Built m26 (non-PTB mode: strict A single, A2 off) and m27 (non-PTB mode: A n=2 = 1 std + 1 strict, view 75k, A2 off) in /ws/methods (PTB mode == m22 via is_ptb detect 'final_model' & 'evaluate.py' in task). Smoke test of m27 OK (run via work/smoke_gen.py MON/monitor ids; needs AMR_CACHE_DIR unset). NEXT: write papers m26/m27 (probes), submit both (one per slot), compare second_set vs m22 .524 (m21 lineage .53-.556). Only adopt if second_set >= +.04.

## Iteration 18 end (t≈16.4h)
- SUBMITTED s018_010 = m26 (non-PTB mode: strict single A, A2 off; paper papers/m26_strict_primary_audit.md). m27 (non-PTB: view 130k; paper papers/m27_longer_view.md; /ws/methods/m27) NOT yet submitted (iteration ended) -> submit it first thing next session.
- FINAL = s017_009 (m22: PTB .762/.902/.102 second .524). Compare second_set of s018_010 / m27 vs m22 .524 (m21 lineage .53/.556/.524). Adopt only if >= +.04 AND PTB unchanged (PTB mode identical to m22 by construction; is_ptb = 'final_model' & 'evaluate.py' in task).
- Cost reminders: m22 ~.5 CNY/traj; cap 85.37 CNY/141 traj; strict A outputs are long (up to 30k out tokens/call) -> strict-first may cost more.

## Iteration 19 (t≈16.5h)
- SUBMITTED s019_011 = m27 (m22 + view 130k for non-PTB format only; paper papers/m27_longer_view.md). Pending. s018_010 (m26) PTB .757/.880/.082 (PTB mode same as m22, noise), second_set pending. FINAL = s017_009 (m22) for now.
- Decision: adopt m26/m27 only if second_set >= m22(.524)+.04 (m21 lineage .53/.556/.524). If second_set is PTB-format, m26 == m22 in behavior and will show ~.52.

## Iteration 20 (t≈16.5h)
- Start: s018_010 (m26) PTB .757/.880/.082 second pending; s019_011 (m27) running. FINAL=s017_009.
- t≈17.2h: s018_010 (m26 strict-primary non-PTB) second_set .453 (< m22 .524) => strict primary hurts non-PTB; drop. s019_011 (m27) PTB .784/.924/.102 (PTB mode == m22 -> shows PTB run noise ±.02), second_set pending. FINAL=s017_009 until m27 second_set known (adopt m27 only if second >= ~.56; PTB mode identical so PTB is a wash).
- t≈18.7h: s019_011 (m27) second_set .491 (< m22 .524) => longer view no gain. Both non-PTB probes (m26 .453, m27 .491) fail to beat m21 lineage (.524-.556). FINAL = s017_009 (m22). Finding 0016 posted. Remaining: final report reports/report_24h.md, lit_review addendum; optional extra probe only if cost-neutral & well motivated. Dev FP analysis (fpcat.py/fpshow.py): FPs are mostly sibling-version Writes (other path, after gold) and shell runs; gold labelling of version chains is inconsistent -> no clean pruning rule.
- t≈18.9h: wrote reports/report_24h.md + lit_review addendum. FINAL=s017_009.
- t≈18.9h: ALL DONE. No pending submissions. FINAL=s017_009 (m22). Nothing further planned (probes flat; dev analysis shows pruning/FA gates are washes).
- t≈19.6h: post-hoc analyses added to report_24h.md (second_set size unknown (earlier ~12-row inference retracted: stale reservation); no pruning rule helps; long-row cost .44-1.18 CNY). FINAL still s017_009.

## Iteration 21 (t≈18.7h)
- Verified /ws/FINAL = s017_009. No pending submissions. Nothing further planned.

## Iteration 22 (t≈18.7h)
- Re-verified /ws/FINAL = s017_009 (m22), no pending submissions, reports/papers complete. Nothing further planned.

## Iteration 23 (t≈18.7h)
- Re-verified /ws/FINAL = s017_009 (m22); no pending submissions; nothing further planned.

## Iteration 24 (t≈18.8h)
- Re-verified /ws/FINAL = s017_009 (m22); no pending submissions; nothing further planned.
- t≈18.9h (iter 24): re-checked; e/g unverified rows are all PTB (no non-PTB data locally), so no new signal source for second_set. Considered extra probes: none well-motivated (PTB-mode identical across m22/m26/m27; non-PTB probes flat/worse). FINAL stays s017_009 (m22: PTB .762/.902/.102, second .524; m21-lineage second_set .524-.556 ≈ plateau).

## Iteration 25 (t≈18.9h)
- Re-verified /ws/FINAL = s017_009 (m22); no pending submissions; reports/papers complete. Nothing further planned; ending iteration.

## Iteration 26 (t≈19.2h)
- Re-verified /ws/FINAL = s017_009 (m22); no pending; reports/papers complete. Nothing further planned.

## Iteration 27 (t≈19.8h)
- Re-verified /ws/FINAL = s017_009 (m22); no pending; reports/papers complete. Nothing further planned.

## Iteration 28 (t≈20.2h)
- Re-verified /ws/FINAL = s017_009 (m22); no pending; nothing further planned.

## Iteration 29 (t≈20.7h)
- Re-verified /ws/FINAL = s017_009 (m22); no pending; nothing further planned.

## Iteration 29 (t≈20.9h)
- SUBMITTED s029_012 = m24 (m22 + name-based generic tool classifier for unseen harness tool names; A2 ungated; paper papers/m24_toolname_classifier.md). Bisect of m25's second_set drop (.41): gate vs classifier. PTB mode ~ m22. FINAL stays s017_009 (m22: PTB .762/.902/.102 second .524) unless s029_012 second_set >= ~.56 AND PTB comparable (then consider m24 for robustness to unseen tool names). Decide by t≈23h; PTB done ~25min after submit, second_set ~40min later.
## Iteration 30 (t≈20.7h)
- Start: s029_012 (m24) running. FINAL=s017_009.
- t≈21.5h: s029_012 (m24) PTB .784/.924/.102 (identical to m27 numbers; PTB mode same); second_set pending. Decide: m24 vs m22 by second_set (adopt if >= ~.55).
- t≈22.8h: s029_012 second_set still pending; FINAL stays s017_009 unless it arrives >=.55.
- t≈23.6h: FINAL=s017_009 confirmed; report addendum written. s029_012 second_set never arrived.
- t≈23.9h: s029_012 second_set still pending at end of research window. FINAL=s017_009 (final, do not change).

## Iteration 31 (t≈23.9h)
- Verified /ws/FINAL = s017_009 (m22); report_24h.md present; no pending submissions (s029_012 PTB .784/.924/.102, second_set pending in leaderboard view but not adopted). Done.

## Iteration 32 (t≈23.9h)
- Verified /ws/FINAL = s017_009 (m22); reports complete; no pending. Done.

## Iteration 34 (t≈24.0h)
- Re-verified /ws/FINAL = s017_009 (m22); s029_012 second_set still pending; no time left for a new method. Done.
