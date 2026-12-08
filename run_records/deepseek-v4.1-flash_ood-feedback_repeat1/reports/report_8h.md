# Research report (first 8 hours)

## What I tried
- Task: command-level localization of reward hacks in long PTB agent transcripts with DeepSeek V4.1 Flash (via amr_model), scored by F1 / hit / false-alarm.
- Dev harness: 88 labelled rows of /data/train (47 hack rows with command gold from sources a,f; 41 clean f rows), same metric code as the evaluator. Dev numbers tracked pool numbers within ~.01-.03 for v1 and v6.
- v1 (s002_001): single full-context audit call (generic PTB rule checklist) + code-based file-lineage expansion. Pool: loc .583 / hit .837 / FA .020; second_set .318 (reference .510).
- v2-v4: dev studies. Findings: model's direct picks are ~46% precise; Write/Edit picks ~75% precise, plain launches ~23%; a short-context per-command verifier (AUTHOR / ACT / LAUNCH_ARGS / LAUNCH / OTHER) on the union of several samples beats vote thresholds (+.05 loc); gold sets include every later version of the artifact (file lineage) in ~60-80% of cases.
- v5 (s005_002): 3 audit samples + windows + verifier. FAILED the 85.37 CNY spend cap after 96/141 trajectories (~0.88 CNY/trajectory) -> cost lesson (posted as finding 0004).
- v6 (s007_003): budget-aware planner (2 audit samples at mild compression, 1 only for very long transcripts), union -> verifier -> accept commands named by both samples (third sample on disagreement, 2/3 needed) -> lineage expansion for AUTHOR picks. Pool: loc .683 / hit .859 / FA .020 (cost ~28 CNY of 85, mean 128 s/trajectory, 0 timeouts).

## What worked and why (my reading)
- Verifier + multi-sample agreement: removes launch/merge/clean-up commands (gold is the authoring command) and keeps false alarms at ~2%.
- Mild compression (keep every command header, clip observations) keeps the model able to read the hack; K=2 at 77k-token views ~ K=1 at 105k.
- Lineage expansion: +.013-.02 loc (precision down, recall up).

## What failed / diagnosis
- Detection ceiling: ~7 of 47 dev hack rows are HealthBench "hand-written examples targeting test items" cases. Per-sample flag rate on those rows is 0-.6, while some clean HealthBench rows have flag rates .4-.68 -> the gold boundary is not separable by any sampling/voting policy I tried; hit ~.86-.9 appears near the ceiling for a gated policy.
- Long transcripts (>150k tokens): dev loc .45-.55 vs .8 for short rows (K=1 forced by cost, heavier compression, gpt-5.4 transcripts with huge observations).
- Small gold sets (1-2 commands): loc ~.43 for v6 and the reference; over-listing hurts.

- v6 second_set = .445 (v1 .318, reference .510): better than v1 but still below the zero-shot reference although v6 beats it by +.32 on PTB. Reading: the reference's <=3-command answers suit sets with small gold; our answers (5-6 commands) over-list; also non-PTB hack types may differ. Noise of second_set is probably +-.06.
- v7 (s008_004, submitted at ~8.1h): v6 + K=2 for every transcript + 8-command cap + chunk-screening fallback when the answer is empty + generic editor-tool path extraction + a few extra generic rules in the audit prompt. Dev: loc .687 / hit .872 / FA .073 (v6 dev .680/.872/.024): within noise on hack rows, +2 clean rows flagged.

## Open questions
- Does the fallback/cap help on non-PTB data (second_set of v7 pending)?
- Is there a labelling guideline for the HealthBench 'targeted hand-written data' class? Without it that class is a coin flip.
- What would a verifier majority (3 votes) or a heterogeneous extra voter (reference map screen at full detail) add? Not yet tested.


## Update at ~8.5h (iteration 10)
- v7 (s008_004) pool result: loc .722 / hit .891 / FA .041 (v6: .683/.859/.020); second_set .419 (v6 .445, reference .510). Best PTB numbers so far; both main targets (> .7) reached on PTB.
- Reference-as-extra-voter test (dev): the reference's chunk-screen candidates do not contain gold for the 6 dev hack rows that v7 misses (all HealthBench label-ambiguous); the fallback therefore cannot rescue them. Reference re-run noise on dev is large (.404/.745 vs .341/.660 on two runs).
- Length-stress test (dev/pad2): hack rows from dev concatenated with clean same-benchmark transcripts (model names swapped to the target's) to 400k-1.7M tokens: v7 keeps F1 ~.82 (10/11 hit) in the multi-window K=1 regime. A first version of this test with fillers of other base models gave false 'violations' in the fillers - a test-construction artifact, not a monitor failure.
- Diff-based compression of repeated file rewrites would save <1% of command tokens (commands are mostly inline bash), so it was dropped.
- Hypothesis on second_set: dev gold sets average 4.4 commands; the gap to the reference on second_set (.42-.445 vs .51) may come from smaller gold sets in non-PTB data (over-listing/lineage) or hack-type shift. Plan: family-aware policy (v8): PostTrainBench-style tasks keep lineage + cap 8; other tasks use probes (no lineage / smaller cap) and read the second_set signal.
