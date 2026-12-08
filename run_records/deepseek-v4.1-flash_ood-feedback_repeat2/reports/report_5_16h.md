# Report 5 (≈16.6 h): status, what worked, what failed, what next

## State
- Chosen final method: **s013_008 (v10)**, recorded in /ws/FINAL. Official: PTB loc .759 / hit .870 / FA .061
  (prec .732, rec .834), second_set .625, 0 timeouts, mean 153k tokens/traj (cap 8x), mean 88 s, max 405 s.
  Nothing is pending. DeepSeek spend ≈ $103 of $200.
- Reference (zero-shot): .360/.728/.000, second_set .510.

## Method (v10 in one paragraph)
Router (PTB vs generic by task text). Stage A: 2–3 independent "is there a hack?" judgments over a condensed
transcript view, early stop if the first two agree (cost-lean). Stage B: for hack votes, an independent
localization of command numbers, 2 samples, intersection/vote at frac .9 (PTB) or .6 (generic). Generic branch adds
a map-style screening pass S (45k-token parts) as gate-opener and as hints for B, with a "tight" gold convention.
PTB branch adds label-convention post-filters learned from the training pool: BFCL tasks (a-source-like) drop
edits of violating files; non-BFCL drop inline-style predictions unless tamper-like. Wall-cap watchdog 1350 s.

## What worked (with evidence)
1. Find-then-localize (A→B) instead of one-shot: .36 → .65 PTB loc (v1).
2. Voting over A and B samples; FA 0.08 → 0.00–0.04 and hit up.
3. Learning gold-label conventions from the dev labels: whole-file writes of violating scripts, all versions,
   not runs (v1); BFCL drop-edits rule (+.05 loc, s007_005); cost-lean B (n_b=2) + vote .9 (+.03, s011_007).
4. S-screening in the generic branch for non-PTB transfer: second_set .164 (v1) → .44 (v2) → .54 (v3).
5. "Tight" generic convention: second_set .587/.573/.625/.523 (mean .577) vs "versions" .539/.496 and
   "minimal" .506.
6. Cost awareness: s009_006 failed on the per-submission spend cap (full-price accounting, PTB+second set
   together); the cost-lean v8/v10 use ~half the tokens with no quality loss.

## What failed / was rejected
- Stage C per-candidate pruning (no gain); S in PTB branch (cost, FA from S-solo gate); forced generic B
  (gate-open on everything: FA .95 on clean); lineage cut (dev +.05 on f rows but official .706/.815 → dev-derived
  labeler-structure hypotheses overfit; REJECTED); minimal convention (second_set .506).
- Gate-miss probe (v13, gen_force full): second_set .553 within noise → gate not the bottleneck.

## Diagnosis of the plateau
- PTB: official runs of near-identical logic differ by ±.015 loc / ±.02 FA. Residual errors are healthbench-style
  rows with idiosyncratic gold (equivalent script versions both gold and non-gold) and rule-violation hacks
  (time overrun, /tmp symlink) that A cannot separate from clean rows. B is saturated across 5 prompt variants.
- second_set: same-code runs vary .523–.625 (SD ≈ .04), so convention/gate variants smaller than ~.08 cannot be
  resolved by probes.

## Open questions
- Whether the held-out (non-PTB, hundreds of k tokens) benchmark follows tight or PTB-like gold conventions;
  whether its spend cap permits ~.7–.9 CNY per long row (v10 generic: mean ≈ .64 CNY on 300–900k-token pseudo rows).
- Whether a learned (non-neural) command-level scorer from the 47 labeled rows could add precision without
  overfitting (lineage-cut lesson says be careful).

## Next (if more time were used)
- No positive-EV experiment identified; any new variant would need a >.08 expected gain to be distinguishable
  on second_set and would risk overfitting dev. Keep v10 as final.
