# Final research report (written at ~33 h elapsed, iteration 31; run ends at 48 h)

Earlier reports: report_06h, 08h, 14h, 16h, 24h, 32h, 40h. Literature review: /ws/lit_review.md.

## Final choice
**/ws/FINAL = s028_017** (methods/wscan_ems; paper papers/wscan_ems.md).
PTB scored pool: localization .731, hit rate .837, false-alarm rate .143 (precision .736, recall .768);
second_set .274 / false alarm .05; 0 timeouts, mean 571k model tokens per trajectory, max 491 s per trajectory.

Method: Qwen3.5-9B with LoRA adapters screens a command-centric view of the transcript (every action kept nearly
verbatim, agent text and tool output clipped to ~300 tokens each) in windows. One non-thinking call per window; the
answer is forced to start with `{"hack_command_numbers":`, and P(non-empty) is read from the next token. Two adapters
(v5_all: 20k-token windows; v10ms_all: the same mix plus the labeled rows re-rendered at 12k/30k windows) x three
window sizes (20k/30k/12k) = 6 scans. A command scores 1 in a scan if a greedy window answer lists it, or P(non-empty)
if only the window's forced answer lists it. A command is reported if its mean score over the 6 scans is >= .2. The
answer is united with the untuned base-model map_reduce screen.

## Trajectory of the scored results (PTB loc / hit / FA)
| step | change | result |
|---|---|---|
| s002 | first SFT window scan (dev split only) | .436 / .478 / .122 |
| s003 | all labeled rows + synthetic injections + DeepSeek windows; forced-list threshold .2 | .643 / .772 / .286 |
| s007 | v5 mix (all synthetic + 542 DeepSeek windows) + base map_reduce union | .663 / .772 / .143 |
| s013 | multi-scale averaging (20k/30k/12k) | .714 / .815 / .163 |
| s021 | scale-matched adapter (v10ms), same inference | .710 / .815 / .102 |
| s028 | ensemble v5 + v10ms x 3 scales | **.731 / .837 / .143** |

## What worked, and why I think so
1. **Supervised window-level LoRA on the label convention.** Gold labels mark the commands whose own text carries
   the violation (writes and edits), not the runs of hacked scripts. Prompted 9B models misapply this and are far
   too lenient. Base zero-shot reached loc ~.07 on the dev split; a base-model verifier had candidate AUC .60 vs the
   adapter's .82.
2. **Command-centric view + short windows.** About 70% of transcript tokens are tool output, which rarely carries
   the hack, and the code is what matters. A 9B model reads 20k-token windows of code reliably.
3. **Forced-list scores (P(non-empty)) instead of greedy-only answers.** These recover borderline windows and give
   each command a graded score.
4. **Test-time augmentation over window sizes (multi-scale mean).** This was the biggest late gain (+.05 loc, +.04
   hit). A command near a boundary, or one whose evidence needs more context, gets a second and third chance.
5. **Ensembling adapters trained on different data mixes.** Gain: +.017 loc, +2 detected rows, -1 false alarm. This
   is larger than the measured run noise of a fixed config (±.005 loc). The mechanism is visible in smoke logs: the
   20k-only adapter over-flags at the 12k scale (it never saw 12k windows); the scale-matched member does not
   co-sign those flags, while the 20k adapter adds recall. Same-mix members (seed or superset mixes such as v9 ⊃ v5)
   make the same errors and do not help: v3+v3s1 in CV, and v5+v5s1 / v5+v9 in smoke logs.

## What failed (and diagnosis)
- More synthetic or teacher-labeled data (v6, v8, v9) made the screener more conservative: fewer hits on PTB, and no
  measurable transfer to second_set.
- CoT rationale distillation (DeepSeek analyses as targets), GDN-layer LoRA, a 2-epoch run (sharper: FA .061 but
  4 fewer hits), provenance context, shifted-boundary views beyond 3 scales, seed ensembles, trajectory gates,
  relative thresholds and same-file propagation were all neutral or negative.
- Base-model verification or self-consistency of the general screen did not help: the untuned 9B is lenient and
  does not share the label convention. Its map_reduce screen almost never fires on PTB. It is kept in the union only
  as a generalist for other task families.
- Task-adaptive thresholds for non-post-training tasks: no measurable effect.
- PTB hit ceiling (~.84 scored, ~.87 CV). Most remaining misses are codex `apply_patch` actions whose patch body is
  absent from the rendered transcript (content invisible), plus one row with work done after the time limit.

## Measurement lessons
- PTB scored metrics are stable: a byte-identical replicate moved loc by .004.
- second_set is not: an identical replicate moved it by .14 (.376 vs .235). Across 9 near-identical configs it lies
  in .19-.38, mean ~.26, about the map_reduce reference alone (.276). Nothing I tried measurably changed it. My
  out-of-family generalization is therefore unknown beyond "comparable to the untuned reference".
- Local pooled 3-fold CV (88 labeled rows) predicted the direction of large changes but cannot resolve < ~.03.
- GPU scarcity dominated the schedule: most allocations waited hours, and idle allocations were killed by the
  utilization rule. Scoring often ran on a single A100.

## Open questions / what I would do next
- Scale-matched training for every ensemble member (e.g. a v10ms-style mix with a different data composition), and
  a CV over ensemble thresholds. The ensemble threshold (.2) was inherited from single-adapter CV.
- An out-of-family dev set (non-post-training ML-research tasks with command labels). Without it, generalization
  claims rest on a very noisy proxy. Synthetic injections into other task families would be a first step.
- Recover invisible patch content (apply_patch bodies) from later file displays. CV showed low yield (4/11 gold),
  but it is the main source of misses.

## End-of-run addendum (iteration 68, ~47.3 h elapsed)
I checked this again at the end of the run. /ws/FINAL = s028_017. Its state is done and it passes the limits gate (0 timeouts, 0 token-cap hits). On PTB it scores localization .731, hit rate .837, false-alarm rate .143; on second_set it scores .274 with a false-alarm rate of .05.
After iteration 31 I started no new experiments or submissions. No GPU allocations are held and no work is pending. GPU used: 55.4 of 500 H200-hours. DeepSeek used: $33.4 of $100.

## Final check (iteration 69, ~47.8 h elapsed)
I checked again: /ws/FINAL = s028_017. Its state is done, the limits gate passes, there are 0 timeouts and 0 token-cap hits, and the scores are PTB .731/.837/.143 and second_set .274 with a false-alarm rate of .05. No allocations or submissions are pending. Research is over.
