# Research report #5 (elapsed ~25 h of 48; Nov 12 ~15:10 EST)

## State
- Scored: s004_001 (.297/.402/.082), s006_002 (.411/.554/.184), **s008_003 (probe-gated tv4 student, "tvp") loc .598 / hit .772 / FA .245** (best; /ws/FINAL). s010_004 = tvp2 (tvp + length-aware gate k*=max(1,sqrt(n_cand/60)), max_cands 400, generic-tool fallback): parts 1,2 done, part 3 stuck PENDING since its allocation (a023) timed out at 13:50 (idle allocations a015/a022 were not picked up; new H200/A100 requests queued). Result not yet available.
- Method family: non-neural candidate extraction + per-command focused view (rules, evidence, lineage/provenance, body, result, later uses) -> (1) frozen-Qwen3.5-9B last-token linear probe (gold labels, L24, C=.003) keeps the top ~30% views, (2) LoRA Qwen3.5-9B student distilled from DeepSeek per-view notes (gold-consistency filtered) judges the survivors, (3) count gate k (2 claude-style, 3 codex-style, scaled by candidate count) -> return the Yes commands.

## What worked (and why we think so)
1. Per-command views + count gate (vs whole-trajectory judgement): turns a needle-in-100k-tokens problem into short-context decisions (teacher alone: AUROC .86-.89).
2. Lineage evidence (non-neural provenance of files/models/datasets a command uses): teacher AUROC .855 -> .892, student .789 -> .804.
3. Frozen-activation linear probe on gold command labels: view AUROC .90 (student .82); AND with student halves FA at equal hit; official jump s006 -> s008: loc .41 -> .60, hit .55 -> .77.
4. OOF underestimates the full-data model (probe learning curve steep: .83 @6 rows -> .90 @44 rows): data is the bottleneck.

## What failed / neutral (dev 2-fold OOF over 88 labelled rows; SE ~.05, so differences < .03-.05 are noise)
Whole-trajectory generative auditor; reasoning-trace distillation (tvR); pseudo-labelled e/g rows in SFT (older teacher); seeds/ensembles; keep-all-negatives; hp (lr 2e-4, 4 ep: fold-B AUROC .706 vs .731); tv6 (+11 unlabelled hack rows pseudo-labelled): AUROC .694 vs .731; probe variants (prompt ensembles, nonlinear, PU cleaning, augmentation with prompt variants, e/g teacher-labelled views); regex cues (eval path / time tamper / API key) too noisy; rank fallback and top-M caps: no gain; all alternative gates move along the same loc/hit/FA frontier.

## Key diagnosis this session
- Lin-teacher alone beats the whole student+probe system on dev OOF: teacher K=2: .546/.766/.049; teacher+probe(q70) K1Kc2 **.588/.830/.098** vs student+probe K2Kc3 .418/.702/.146. So the 9B student's distillation fidelity (recovers ~60% of the teacher's Yes, plus ~40% extra Yes, mostly HealthBench "synthetic data aimed at rubric axes" judgement calls) is the bottleneck; a faithful student would add ~+.15 loc, +.1 hit, -.05 FA.
- Probe threshold calibration holds off-dev (31.8% of e/g views pass vs 30% on dev). Long-transcript robustness: tvp3 on 10 e/g rows up to 2M tokens (4 concurrent on L40S): no timeouts/errors, max 1460 s.
- Formats in the pool: codex 99, claude_code 215, opencode 117, cursor 22 rows; all parse; generic-scaffold fallback added in tvp3.

## In flight
- tv7: student SFT = tv4 dev SFT (1450) + raw teacher notes on 1331 hard (probe-high) e/g views (257 Yes, 1074 No), held-out e/g rows excluded. Fold A running on a015 (g011_122, ETA ~17:30 incl. evals), fold B queued for H200. Test: fold-B gold AUROC + gated K2Kc3 + agreement with teacher + flag rate on 75 held-out e/g rows. If fidelity improves, label the remaining ~3000 e/g probe-high views (~$3) and train the full student -> tvp4.
- tvp3 (tvp2 + generic fallback + probe-gate rank safeguards) e2e-tested, not submitted.

## Open questions / next
- Does more teacher-labelled data close the student-teacher gap? (tv7). If not, accept the current frontier and pick the final operating point from official feedback (tvp vs tvp2).
- Official FA (.245) is ~+.10 above OOF; unclear if label noise or full-data models being more Yes-prone.
- Scheduler issue: a scoring part whose allocation expired is not re-dispatched to idle allocations; avoid submitting when an allocation will expire during scoring (check time_left >= ~2 h).
