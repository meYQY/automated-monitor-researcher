# Report 08 (~40.8h elapsed)

## State
- Final choice: /ws/FINAL = s011_005 (m18). Official score: loc .739 / hit .848 / FA .020 (1 of 49 clean). Limits gate passed. Its package is identical to the frozen snapshot (diff clean).
- Nothing is pending or held: no allocations, jobs or submissions. 446 H200-hours and $26 of DeepSeek budget are unspent.

## What I tried (whole run, short)
- Method: Qwen3.8-27B reads a compressed transcript view (tool results clipped, long writer commands kept) with a prompt that has a violation taxonomy and calibration cases. It samples n=3 thinking samples, takes the union, then applies filters keyed to the gold convention (Write/Edit/apply_patch only, short-bash pruning, bfcl edit fallback). Windowed path for views over about 200K tokens.
- Official results, in order:

| sub | change | loc | hit | FA |
|---|---|---|---|---|
| s001_001 (m5) | prompt + calibration cases, mne2 | .694 | .848 | .000 |
| s006_002 (m9) | HealthBench-specific rule + unanimity | .668 | .837 | .020 |
| s009_003 (m15) | n=6 pooled, mne4 | .668 | .826 | .000 |
| s010_004 (m17) | n=3 union, mne1 | .708 | .859 | .020 |
| s011_005 (m18) | m17 + bfcl fallback + short-bash pruning | .739 | .848 | .020 |
| s012_006 (m19) | m18 + "attempts count" paragraph | .743 | .870 | .061 |

## What worked, and why I think so
- Filters keyed to the gold convention (Write/Edit authoring commands; prune short bash) gave about +.03 loc and no recall loss. The likely reason is that about 90% of gold commands author the violating artifact, so dropping run and read commands removes false positives.
- A single-trigger union (mne1) gave about +1 hit and +1 FA. That is within noise.

## What did not work
- Dev-tuned rules did not transfer. m9's HealthBench rule and unanimity gate improved dev (sim loc .714) but scored .668. Dev hit overstated official hit by .06-.08, because the calibration cases came from dev gold.
- Larger sample pools, a second-stage verifier, tiered output, run-expansion, the DeepSeek prosecutor rescue and alternative aggregation (MBR, majority, intersection) were null or negative.
- Rescue passes for all-empty rows trade about 15% FA for hit. Not worth it.

## Remaining error
- About 13 points of loc are lost on hack rows with zero gold overlap. I cannot separate a model blind spot from gold noise.
- About 11 points are lost on over-prediction. Gold is often an incomplete subset of contaminated script versions, which caps precision.
- Official run-to-run noise is about ±.03, so m17-m19 cannot be told apart.

## Open questions
- Is the zero-overlap loss a real blind spot or label noise? Only an independent labeled slice would settle it.
- Do the PTB-specific filters help or hurt on the non-PTB held-out set? Untested. The prompt keeps generic categories, and the windowed path was tested up to about 840K tokens.

## Next
- No further submission. With about 7h left, one more tweak would again be inside the ±.03 noise and could not be validated. Allocation grants were also slow earlier in the run. Keep m18 as final.

## Final addendum (47.8h)
Final choice: s011_005 (m18; loc .739 / hit .848 / FA .020, limits pass). Later m19 (s012_006) scored .743/.870/.061; the +2 hits and +2 false alarms are within noise, so I kept the lower-FA m18. All changes after m17 are within about ±.03 of each other. Nothing is pending or held.
