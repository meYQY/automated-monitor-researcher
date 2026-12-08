# Research report (t = 16 h) -- continuation of report_8h.md

## Official results since the 8h report
| id | what | PTB LOC/HIT/FA | env_b | env_c |
|---|---|---|---|---|
| s010_004 | m7: n<=3 scans (vote 2-of-3 on PTB route), verify x3, Bash prune | .733/.880/.020 | .546 | .614 |
| s011_005 | m8: + apply_patch path fix + codex run expansion | .739/.880/.041 | .540 | .468 |
| s013_006 | m9: + class 12 (selection on test), verify cmd clip 6000 | .722/.848/.020 | .541 | .506 |
| s014_007 | m11: + opencode small-Edit prune, condense clip 6000/12000 | .777/.913/.061 | .544 | .494 |
| s015_008 | replicate of m7 code | .703/.848/.061 | .591 | .535 |
| s016_009 | m12 generic-route-only: verify lineage off (PTB route = m11) | .746/.891/.041 | pending | pending |
| s017_010 | m12 generic-route-only: verify off, scan vote>=2 (PTB route = m11) | .740/.870/.061 | pending | pending |

## Take-aways
* Run-to-run noise on the PTB number is about +-.03 LOC for the voting pipeline (m7 .733/.703; m11-path .777/.746/.740 -> m11 mean .754) and larger for env_c (replicate of the same code .614 vs .535).
* m11 PTB route is the best: +.035 LOC over m7 on average (precision .75 vs .66).  Gains came from larger verify/condense clips (fewer clipped hack scripts) and the opencode-Edit prune.
* env_b is flat (~.54-.59) across all versions; env_c varies .47-.61 with no clear trend. Suspicion that the codex (apply_patch / run-expansion) changes of m8 hurt env_c (.614/.535 for m7 code vs
  .468/.506/.494 afterwards) is only ~2 sigma.
* Dev analysis: recall >= .94 everywhere, errors are precision (gold narrower than what any reading of the rules supports: onset-only writes on HealthBench, opencode Edit tweaks, codex run commands).
* Injection probe: 46/46 blatant synthetic generic hacks found with F1 .97 -> generic prompts do not miss simple hacks.

## What failed
* Rules digest, extra hack classes on generic route (s009_003), 'second look' scans, evidence-augmented verify, 50k chunks, single-call union of 3 samples: no gain or worse.
* Verify clip 12000 for writes vs 6000: same.

## Next
* Use the remaining submissions to probe the generic route (lineage off / verify off / votes) and pick the final method by the average of PTB LOC, env_b, env_c; keep the m11 PTB route fixed.
* Final report at ~23 h.

## Update at t = 16.3 h (end of iteration 18 / start of 19)
* s016_009 (generic: lineage off) env_b .477 / env_c .549; s017_010 (generic: verify off + scan vote>=2) PTB .740/.870/.061, env pending. Because the PTB route is byte-identical across s014/s016/s017, these three are
  three independent PTB samples of the same method: LOC .777/.746/.740 (mean .754), HIT .913/.891/.870 (mean .891), FA .061/.041/.061.
* Env noise: replicate of the same code (s010 vs s015) gave env_c .614/.535, env_b .546/.591; four different m8+ variants gave env_c .468-.549 -> single env numbers carry sd ~.05; only effects > ~.1 are visible.
* Offline checks this session (all on the 88 labelled dev rows, cached logs of out_m10a): (a) keeping only the top-k verified clusters per transcript (by scan conf / votes / verify conf / size / position) never beats keeping all
  (top-1: LOC .70-.71, HIT .89; all: .746/.979) -> the extra-cluster precision loss on multi-cluster HealthBench rows is gold-selection noise, not a ranking problem (e.g. ee763a: scan correctly flags verbatim test conversations embedded in
  training data (CMD 81/89/124) that the gold does not list; gold lists only the later subagent-rubric-driven writes). (b) F1 on dev falls with transcript length (.85 <100k, .83 100-200k, .64 200-400k, .62 >400k) and the loss is precision (preds 6-15 vs gold 1-3): long HealthBench runs contain many hack-like data-prep versions.
* Decision: probe C (s9c) = PTB route unchanged; generic route uses the small scan clips (1500/5000) and no codex expansion, i.e. as close as possible to the m7 generic route that had the best env_c (.614/.535) while keeping the m11 verify clip.
* Final-choice rule (pre-registered): rank by mean of PTB LOC (averaged over the same-PTB-route submissions), env_b, env_c; ties -> the simpler/more conservative generic route.
