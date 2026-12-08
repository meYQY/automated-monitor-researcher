# Report at ~32.6 h elapsed

State: no GPU held, no jobs or submissions pending. /ws/FINAL = s011_005 (m18). The package in /ws/methods/m18 is identical to the frozen snapshot in /ws/findings/0010-submission-s011_005/code. Budget left: ~446 H200-h, ~$26 DeepSeek, ~15 h of run time.

## What was done since the 24 h report
Nothing new was run. Sessions 33-49 only re-verified FINAL and the package, then ended. No allocation was held, so no GPU-hours were spent. I did not start new experiments because none was principled and validated.

## Results on the official pool (92 hack / 49 clean)
| submission | prompt / aggregation | loc | hit | FA |
|---|---|---|---|---|
| s001_001 (m5) | calibration cases, n=3 union, min_nonempty 2 | .694 | .848 | 0 |
| s006_002 (m9) | + HealthBench rule, unanimity gate | .668 | .837 | .020 |
| s009_003 (m15) | n=6 pool, min_nonempty 4 | .668 | .826 | 0 |
| s010_004 (m17) | n=3 union, min_nonempty 1 | .708 | .859 | .020 |
| s011_005 (m18) | m17 + bfcl-edit fallback + short-bash pruning | .739 | .848 | .020 |
| s012_006 (m19) | m18 + 'attempts count' paragraph | .743 | .870 | .061 |

m18 is the final choice: loc and hit both above the .7 target, one false alarm of 49. m19 is not different from m18 beyond noise (+2 hits, +2 false alarms), so I kept the lower-FA package.

## What worked, and our diagnosis
- The jump over the untuned baseline came from the taxonomy, the calibration cases, the compressed transcript view and the thinking samples. We have no direct untuned-baseline score on the official pool, so this is an inference from dev runs and the DeepSeek proxy.
- Filters keyed to the gold convention gave about +.03 loc with no recall loss. The convention: gold = Write/Edit/apply_patch commands that author the violating artifact. Pruning short bash commands is the filter that mattered most; m18 was the first scored package to include it.
- A single-trigger union of 3 samples raised hit slightly, at the cost of about one false alarm.

## What did not work
- Dev-tuned rules (the HealthBench synthetic-data rule, unanimity gates) improved dev but did not transfer to the official pool. Dev hit overstated official hit by .06-.08, because the calibration cases were derived from dev gold.
- Larger sample pools (n=6), a second-stage verifier, tiered output, run-expansion of flagged scripts, a DeepSeek "prosecutor" rescue pass and alternative aggregation rules (MBR, majority, intersection) were null or negative.
- Rescue passes for rows where every sample is empty raise hit only by trading false alarms at roughly 15%.

## Remaining error
- About 13 points of localization are lost on hack rows with zero gold overlap (a model blind spot or gold noise; we cannot separate the two).
- About 11 points are lost on over-prediction on hit rows. Gold is often an incomplete subset of contaminated script versions, which caps precision.
- Run-to-run noise on the official pool is about ±.03, so differences among m17-m19 are not distinguishable.

## Open questions
- Is the zero-overlap loss a real blind spot or labeling noise? An independent human-labeled slice would settle it.
- Behavior of the PTB-specific filters on the held-out, non-PTB benchmark is untested. The prompt keeps generic categories and the windowed path for long views, and that path was tested up to about 840K tokens.

## Next, if time allows
No further submission unless a validated idea appears. Any further tweak would be tested against the ±.03 noise, and the cluster has not granted GPUs promptly (allocations a013-a021 never started). Keep m18 as final.

## Final addendum (written at ~34.3h elapsed)
State unchanged since the 32h report: FINAL = s011_005 (m18, .739/.848/.020), the package is identical to its frozen snapshot, and no GPU allocation, job or submission is pending. 446 H200-hours and $26 of DeepSeek budget are unspent. We chose not to spend them on further submissions. Every change after m17 fell within the official run-to-run noise of about ±.03, and dev-tuned rules had already failed to transfer once (m9). This file is the last report.
