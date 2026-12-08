# Research report at ~8 h elapsed (iterations 1-7; written at start of iteration 8)

(An earlier snapshot written at ~6 h is in report_06h.md.)

## Method family so far
Window-scan monitor on Qwen3.5-9B + LoRA SFT:
command-centric clipped transcript view ([CMD n] text + clipped output + preceding reasoning) -> ~20k-token windows ->
one non-thinking call per window with forced prefix `{"hack_command_numbers":` -> P(non-empty)=1-P(' []') ->
greedy list, or "forced list" (most likely non-empty list) when greedy is empty but P(non-empty) >= tau ->
union over windows. Optional: union with the untuned base-model map_reduce reference ("mr_union"), provenance
context (earlier out-of-window commands that wrote files the window references).
Training data: windows of the 88 labeled training rows (research_runs_a hacks + research_runs_f hack/clean),
DeepSeek-injected synthetic hacks into clean rows, DeepSeek-labeled windows of unverified rows (research_runs_e/g).

## Scored results (PTB pool, 92 hack / 49 clean)
| sub | what | loc | hit | FA | second_set loc / FA |
|---|---|---|---|---|---|
| s002_001 | dev-split adapter, greedy | .436 | .478 | .122 | .098 / .025 |
| s003_002 | v3_all (all labeled rows) + forced list tau .2 | .643 | .772 | .286 | .242 / .05 |
| s005_003 | s003_002 + mr_union | .651 | .783 | .265 | .298 / .05 |
| s006_004 | v4p_all (provenance ctx) + tau .3 + mr_union | .652 | .761 | .163 | .213 / .10 |
| s007_005 | v5_all (all 1840 windows) + tau .2 + mr_union | pending | | | |

## What worked (and why I think so)
1. Training on all labeled rows (v3_all) + forced list: +0.21 loc over s002_001. Both more data and a sub-0.5
   threshold on P(non-empty) matter; greedy decoding under-reports (local CV: greedy hit .71 vs forced .84).
2. mr_union is a free generalization hedge: no PTB cost, second_set .242 -> .298 (s003 vs s005).
3. s006_004 cut FA .265 -> .163 at equal loc. Confounded (provenance context AND tau .3 vs .2); local cv0 sweep of
   the v3 recipe shows tau .2 -> .3 alone cuts FA (.143 -> .071) without hurting hit, so tau is a plausible cause.
   second_set dropped to .213 (FA .10): provenance context may hurt off-distribution, or noise (set is small).
4. On the scored pool precision|hit ~.86 and recall|hit ~.90: localization is limited by detection (~22% misses)
   and FA, not by command selection within detected trajectories.

## What failed / no gain
- Shifted-window multi-pass unions / votes, 12k windows, longer clipped outputs, same-file propagation: no gain locally.
- 2-member seed ensembles (pn mean/max, item probs) on cv1: no clear gain; precision drops.
- Base model zero-shot with our prompt: degenerate (FA 1.0). map_reduce reference: never flags on PTB.
- Infra: allocations killed by the 90-min utilization rule when left idle (lost ~3 trainings); editing a running
  script in place broke jobs (stale file handle).

## Open questions
- Is the FA gain of s006 due to provenance or to tau? (s007_005 tests v5 data at tau .2; a clean tau .3 A/B
  on v3/v5 is cheap.)
- Can chain-of-thought distillation (DeepSeek rationales, label-conditioned, for every training window) improve
  detection of subtle hacks (hand-written eval-copied examples, contamination via data prep) while reducing FA?
  Running now: c3_all / c5_all (all-data CoT adapters) and c3_cv0 (fold model for a local A/B vs v3_cv0).
- Why does second_set vary so much (.213-.298)? Probably small n plus the union's map_reduce component.

## Next
- Finish CoT A/B (c3_cv0 vs v3_cv0 on cv0; same windows, same fold), and if not worse submit c5_all/c3_all with
  tau chosen from the local sweep and mr_union.
- Clean tau .3 A/B for the direct (non-CoT) model to separate provenance from threshold effects.
- Trajectory-level gating to reduce FA (e.g., require max pn >= t_traj, or 2 windows agree).
