# Research report at ~20-24 h elapsed (iterations 18-20)

(Earlier: report_06h.md, report_08h.md, report_14h.md, report_16h.md.)

## Status
- Best scored: s013_008 = v5_all LoRA adapter + multi-scale window scan (20k/30k/12k-token windows, mean command
  score >= .2) + union with the base-model map_reduce screen: PTB loc .714, hit .815, FA .163; second_set .376 / FA .025.
  /ws/FINAL = s013_008.
- s016_009 (v9 = v5 + 452 generic synthetic hacks + 3rd real placement, same inference): loc .678 hit .772 FA .122,
  second_set .265 -> worse on both. Third data-growth variant (v6, v9, and v5g capacity) that loses to v5.
- Pending: s019_010 = v5 + 6 views (3 scales x boundary offsets 0 / 0.5) -- probe for second_set (PTB CV saturated).
  Its scoring waits for allocations: since ~23:00 EST only one A100 (a005) has been running; H200 requests are
  estimated to start after the run ends.
- Training: v10ms_all (scale-matched mix: v5 + real rows re-rendered at 12k and 30k, 3448 windows) on the A100,
  ~0.8 min/step, done ~07:30 EST; then submit as wscan_ms10 (same inference as s013_008). v5e2 (2 epochs) queued.

## What I tried (18-24 h)
- Shifted-boundary views (offset half a window) at each scale, pooled 3-fold CV: all subsets of 6 views within noise
  of the 3-scale baseline (hit capped at .872; the 6 CV misses carry no signal in any view).
- Relative within-row thresholds: hurt (high-confidence commands are not more often gold than mid-confidence ones).
- Miss anatomy: codex-format hack rows are missed 4/7 vs 2/40 for other formats. Codex apply_patch commands carry no
  patch body in the transcript; body recovery from later file displays would only cover 4/11 gold apply_patch
  commands -> not pursued. "Work after the timer shows 0:00" occurs in 1 labeled row -> no rule.

## What worked / why (cumulative)
- Supervised window-level LoRA on the label convention (+ synthetic injections + DeepSeek window labels in moderation).
- Forced-list scoring with P(non-empty) and multi-scale averaging (test-time augmentation over window sizes): the
  biggest late gain (+.05 loc, +.04 hit on PTB; +.11 on second_set).
- Union with base map_reduce: neutral on PTB, small gain on second_set.

## What failed
- CoT rationale distillation (FA explodes), GDN-projection LoRA, more pseudo-negative / synthetic windows (model
  becomes conservative), provenance context, seed ensembles, trajectory gates, propagation rules.

## Open questions / next
- Does scale-matched training (v10ms) help MS inference? Does more training (v5e2) help recall?
- Is second_set under-confident (out-of-distribution) so that more views / lower thresholds help there? s019_010 tests
  the views half of that question.
- Final choice: s013_008 unless a pending variant beats it on PTB loc/hit without losing second_set.
