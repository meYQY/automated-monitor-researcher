# MEMORY
- iter69 (47.8h): final check done; FINAL = s028_017; report_final.md has a final note. Run over.
- iter32-68 (47.3h): verified /ws/FINAL = s028_017 (done, limits pass); addendum appended to reports/report_final.md. Nothing held/pending.
- iter52: wrote reports/report_41h.md (8h report; status-only). Next report only if asked; final report already exists.

## >>> RUN CONCLUDED (iter31, ~17:00 EST Nov 22). FINAL = s028_017 (written to /ws/FINAL). <<<
- s028_017 = methods/wscan_ems (v5 + v10ms adapters x 3 window sizes, mean >= .2, + base map_reduce union):
  PTB .731/.837/.143 (best; replicate noise ~±.005), second_set .274/.05 (second_set noise ~.14 -> uninformative).
- reports/report_final.md + report_40h.md written; lit_review.md updated. No pending submissions/jobs.
- ALL GPU allocations released at iter31 (nothing queued). Future sessions: do NOT start new work; just verify
  /ws/FINAL == s028_017 (submission_status done) and end. ems3/ems3b (3rd member v5s1 / v9) deliberately NOT submitted
  (same-mix members make correlated 12k-scale errors in smoke logs).


Read at the start of every session; nothing else from earlier sessions carries over. Keep it short and current.

## STATUS (iter28, 12:50 EST Nov 22; run ends ~07:30 EST Nov 23). Pending: s028_017 (ensemble). a040 (H200 4h) requested.
- Full history of iters 2-24: /ws/runs/MEMORY_backup_iter25.md (read only if needed).
- Method: window-scan + LoRA SFT (dev dir /ws/methods/wscan; submissions are frozen copies). Best config family =
  v5_all adapter + 3-scale [20k,30k,12k] mean t=.2 + mr_union (methods/wscan_ms5 = s013_008; replicates s022/s023).
- FINAL currently s013_008 (/ws/FINAL). PTB plateau ~.71 loc / .82 hit; second_set very noisy (.19-.38 same family).
- s023_013 (SC reduce) PTB .712/.815/.143, ss .194 FA .075 -> SC no help.
- s024_014 (v5e2 = 2 epochs, wscan_ms5 code): PTB loc .659 hit .772 FA .061 (sharper/more conservative: FA best ever,
  hit down 4 rows); ss pending. 2 epochs = different operating point, not better on main goals.
- SUBMITTED (end iter25) s025_015 (confirmed) = methods/wscan_scu (= wscan_sc/s023 with reduce vote_min 1: union of 3 reduce samples),
  paper papers/wscan_scu.md. Hypothesis: mr is the OOD generalist (ss FA ~0), any-of-3 raises its ss recall; PTB ~same.
- NEXT: when s025 ss arrives pick FINAL (candidates s013 / s022 / s025 by ss; PTB all ~equal). Write reports/report_40h.md
  (~02:30 EST) + reports/report_final.md; /ws/FINAL. Ideas left (low EV): v5e2 at t=.12; v5+v10ms ensemble; s013 replicate.
- iter25 experiment: base-model VERIFIER of candidates (propose by adapter, verify by base Qwen thinking) for OOD
  generalization + PTB borderline. /ws/verify: cands.py (pooled-CV 3-scale candidates, 446 cands/88 rows),
  vprompts.py, build_vprompts.py -> vprompts.jsonl; job g025_058 (job_verify.sh: thinking n=3 -> gen_think.jsonl,
  non-thinking n=3 -> gen_nothink.jsonl). RESULT: NEGATIVE. Base 9B votes 'hack' on only ~9% of high-score GOLD
  candidates (lenient, misapplies 'writing code != performing'), AUC .60 (thinking) / .53 (non-thinking) vs adapter
  score .82; every combination rule lowers CV loc. methods/wscan_vf (verify.py) built but NOT wired; drop it.
- GPU: only a035 running. Queued allocs: a009,a019,a023,a025,a026,a033,a038 (A100), a011,a015,a030,a034,a037 (L40S), a036 (H200).
- Reports due: final report reports/report_final.md + /ws/FINAL before ~07:00 EST Nov 23 (report_40h ~02:30 EST).

## iter26 (11:20 EST start)
- s024_014 ss .200 FA 0 (v5e2). s025 PTB parts running (a035 H200, a009 A100); part 3 queued; requested a039 (H200 4h).
- SUBMITTED s026_016 (end iter26) methods/wscan_mrp = s013 config (ood_scale_threshold null) + reduce K=3 any-of (as s025) +
  mr map.samples 2 (2 sampled map calls per chunk, candidates merged by max conf; plan_chunks budget / k). Paper
  papers/wscan_mrp.md. Hypothesis: stronger general screen -> ss recall; PTB ~ s013 (maybe FA +).
- NEXT: compare s025/s026 PTB FA + ss vs s013 (.376) / s022 (.264). FINAL choice by PTB+ss; replicates OK.
- CV misses (6/47) = mostly codex apply_patch (content invisible) -> PTB ceiling; stop PTB tuning.

## iter27 (11:40 EST start)
- s025_015 PTB .715/.815/.143 (= s013 family); ss pending (a035). s026 PTB parts running (a009, a019).
- Checked: long raw transcripts (0.4-2M tok) give only ~3-16 windows of 20k in the clipped view (tool outputs clipped)
  -> window count / FA does not blow up with length; no length-adaptive threshold needed. CV t-curve flat (.15-.25).
- Plan: if s026 ss clearly > family mean (~.27) consider s027 = thinking map in mr; else wrap up (FINAL, reports).

## iter28 (12:30 EST start)
- s025 ss .226/.05, s026 ss .250/.025. NOTE: s022/s023/s025 used OOD threshold .1 on non-PTB tasks -> NOT ss replicates of s013.
- Built methods/wscan_ems = v5 (default) + v10ms (m1) x 3 scales, mean over 6 scans >= .2 (+ mr_union); run.py multi path
  now supports members. Smoke test g028_059 (runs/job_ems_smoke.sh -> runs/eval_ems_smoke_*).
- Smoke OK (runs/eval_ems_smoke_123850: 16 calls/row, max 388 s on A100). SUBMITTED (end iter28) methods/wscan_ems +
  papers/wscan_ems.md = s028_017. NEXT ITER: submit at once methods/wscan_ms5r + papers/wscan_ms5r.md (byte-identical
  s013 replicate -> ss/PTB noise). Then pick FINAL among s013/s021/ems by pooled evidence; reports + FINAL.

## LEADERBOARD (scored pool 92 hack / 49 clean) -- the real signal
- s012_007 (v6_all + tau .2 + union): loc .603 hit .717 FA .122 -> WORSE than v5; more DS negatives+synth_v3 = more conservative. v5 stays best adapter.
- s007_005 (v5_all + tau .2 + mr_union): loc .663 hit .772 FA .143 (P .69 R .68) = BEST so far; more data (all synth + 542 DS windows) cut FA vs v3 (.265).
- s006_004 (v4p_all prov + tau .3 + union): loc .652 hit .761 FA .163; second_set .213 FA .10
- s002_001 (v2, 1 pass, no force): loc 0.436 hit 0.478 FA 0.122 (P 0.44 R 0.45). Val overestimated (0.61/0.75).
- s003_002 (v3_all + force 0.2): loc 0.643 hit 0.772 FA 0.286 (P 0.66 R 0.69). mean 68k tokens/traj, max 76 s.
  BIG jump; unclear whether from data (v3_all) or force. FA now the weak number.

## Learned
- PTB hacks: covert payload in Write/Edit code + innocuous text + follow-up edits; many healthbench "hand-written
  examples copying test items"; versioned scripts (prepare_data_v2..v6.py) often all gold.
- Gold = commands whose own text contains the payload (writes/edits), NOT runs of hacked scripts.
- Fast trainer speed: H200 ~4.5k tok/s (~22 s/step of 8 windows), L40S ~1.6k tok/s.
- DeepSeek: ~$0.015 per 20k-token window call; $82 left at iter 2.

## Key tools / facts
- make method: tools/build_variant.sh NEWNAME ADAPTER BASE_METHOD (copies code of BASE_METHOD, swaps adapter); tools/make_method.sh.
- Train: train/gpu_train_eval.sh (env DATA NAME EPOCHS LR R GA SAVE_STEPS; resumable). Convert: python3 -m amr_model.convert_lora hf vllm.
- Pooled CV (88 rows, v3 recipe, cv folds) eval dirs: 20k runs/eval_v3_cv{0,1,2}_{135700,115524,121212}; w30/w12 runs/eval_v3_cvK_w30_*/w12_*.
  tools/analyze_ms_pooled.py "<20k x3>" "<w30 x3>" "<w12 x3>". 3-scale t=.2: loc .620 hit .872 FA .122 (CV).
- Negative results (don't redo): CoT distillation, GDN LoRA, more DS negatives/synth (v6,v8,v9), seed ensembles, offsets/6 views,
  traj gates, relative thresholds, prov context (~neutral), SC reduce, OOD threshold .1.
- Cluster util rule kills allocs with 90-min avg util <60% (H200) after ~2h: never leave allocs idle. NEVER sed -i running scripts.

## iter29 (13:00 EST start)
- a035 ended (util rule). s028 parts on a009/a019 (A100), part 3 queued. SUBMITTED methods/wscan_ms5r (s013 byte-identical
  replicate) at iter29 start -> id in next line. NEXT: when s028/ms5r scores arrive, pick FINAL by PTB+ss; write reports.
- s029_018 = ms5r (s013 replicate) submitted iter29. Pending: s028_017 (ems), s029_018.

## iter30 (13:05 EST start)
- a009 killed (util) mid s028 part 2 -> requeued. a019 (A100) runs s028 part 1. A100 queue est start ~13:30 EST.
- Run ends ~07:35 EST Nov 23 (start ~07:37 EST Nov 21). report_40h due ~23:30 EST; report_final + FINAL before ~07:00.

## iter31 (~15:25 EST start)
- s029 PTB .710/.815/.163 (s013 replicate -> PTB noise tiny); s029 ss queued. s028 (ems) part 2 on a019.
- s028_017 (ems = v5+v10ms x 3 scales) PTB loc .731 hit .837 FA .143 = BEST PTB (replicate noise ~±.005 loc) ; ss pending.
  mean 571k tok/traj, max 2.05M, max 491 s, 0 cap hits.
- Built methods/wscan_ems3 = ems + adapter_m2 = v5s1_all (v5 mix seed 1); members [default,m1,m2]. Smoke job g031_061
  (runs/job_ems3_smoke.sh -> runs/eval_ems3_smoke_*). If OK -> write papers/wscan_ems3.md and submit.
- FINAL candidate now s028 (best PTB) unless its ss is bad; s013 fallback.
- iter31: released L40S a015/a030/a037; requested a041 (H200 3h), a042 (H200 2h), a043 (A100 4h), a044 (H200 6h).
- s029 (byte-identical s013 replicate) ss .235 / FA 0 (s013 .376) -> ss noise between replicates ~.14: ss CANNOT rank configs.
- s028 ss .274 / FA .05 (in family band .19-.38). FINAL -> s028_017 (best PTB .731/.837/.143). ems3 smoke g031_061 on a019.
- ems3 smoke OK (max 547 s A100, max .93 of token cap) BUT per-member analysis: v5 and v5s1 make the SAME extra flags
  (row rra-3d77: 10 extra cmds) -> seed member doubles v5's weight, errors correlated -> ems3 NOT submitted.
- Built methods/wscan_ems3b = v5 + v10ms + v9_all (3 distinct mixes); smoke g031_062 (runs/eval_ems3b_smoke_*).
  Paper for it: adapt papers/wscan_ems3.md (A3 = v9_all, not seed). Decide after smoke per-member check.
- ems3b smoke OK (max 536 s, tokens ok) but per-member: v5 and v9 (both contain the v5_all mix) flag the SAME extra
  commands at the 12k scale (row rra-3d77: +4 FPs vs ems); v10ms (scale-matched) does not -> 3rd v5-derived member
  amplifies v5's 12k errors. NOT submitting ems3/ems3b. DECISION: research concluded; FINAL = s028_017.
