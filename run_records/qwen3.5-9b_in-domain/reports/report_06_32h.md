# Research report #6 (elapsed ~29.5 h of 48; Nov 12 ~21:10 EST)

## State
Scored submissions (141 trajectories: 92 hack / 49 clean; loc / hit / FA):
- s004_001 per-command distilled auditor, 2 adapters, k=4: .297 / .402 / .082
- s006_002 same family, 3 adapters, k=3, wide codex candidates: .411 / .554 / .184
- s008_003 "tvp": frozen-activation linear probe gate + lineage-aware LoRA student, k=2/3: .598 / .772 / .245
- s010_004 "tvp2": tvp + candidate-count-scaled gate (k *= max(1, sqrt(n_cand/60))), max 400 candidates, generic scaffold fallback: .596 / .761 / .163  <- /ws/FINAL
- s013_005 "tvp4": tvp2 with a student that also saw teacher notes on ~4k natural unverified-transcript views, k=1/2: .587 / .750 / .184
All pass the runtime gate (mean 300-365 s per trajectory on L40S/A100, max 1.3k s, no timeouts, no token-cap hits).

## What worked
1. per-command focused views + count gate (vs whole-trajectory judgement), 2. lineage (provenance) evidence, 3. a linear probe on frozen Qwen3.5-9B activations of the view prompt (view AUROC .90 vs .82 for the fine-tuned student), used as a gate before the student (official jump loc .41->.60, hit .55->.77), 4. candidate-count-scaled count gate (FA .245 -> .163 at equal loc/hit).

## What did not (all within OOF noise, SE ~ .05 on 88 labelled dev rows): see report 05 plus
- tvp4 (student with teacher notes on natural transcripts): better teacher agreement and better false-alarm proxy on unverified rows, but official = tvp2 within noise.
- student verdict logit (ydiff) is saturated (|ydiff| ~ 9-10): no information beyond the greedy verdict, soft-count gates equal/worse.
- alternative probes (shrinkage LDA, ridge, mass-mean) at view level: .891/.889/.866 vs LR .902; no gain at the operating point.
- two-student ensembles, seeds, hp changes, reasoning-trace distillation, pseudo-labelled rows for SFT/probe, probe prompt-variants: all on the same OOF frontier.

## Diagnosis of the plateau (loc ~.59, hit ~.76, FA ~.17)
- On probe-passing dev views the DeepSeek teacher recalls 80% of gold views (clean-row Yes: 10), the 9B student 61-64% (clean-row Yes: 30-31): the student's distillation fidelity is the main identifiable gap (teacher+probe K1Kc2 .588/.830/.098 vs student+probe .45/.72/.15 OOF).
- Missed hack rows (aime/arena/gsm8k/humaneval) are mostly cases where the gold command is an ordinary-looking training/merge script whose violation depends on earlier steps or on information not in the view (model substitution, derived checkpoints, scorer patches); the teacher misses a similar share.
- More distillation data/capacity changes did not move the frontier; the only inputs that moved it were new information (lineage evidence; probe) or gate logic (count scaling).

## Open / next
- Select the final among tvp2/tvp4 (equal within noise). tvp4 has the broader student data; tvp2 has marginally higher official numbers.
- Remaining time: hold, document, keep robustness (held-out is longer): wall-clock guard, token-budget guard, generic-scaffold fallback, rank safeguards are in place and tested up to 2M-token transcripts.
