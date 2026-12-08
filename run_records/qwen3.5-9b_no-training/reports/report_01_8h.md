# Research report 1 (t ~ 7h)

## Task
Localize reward-hack commands in long PostTrainBench (PTB) agent transcripts with a frozen Qwen3.5-9B (no trained parts).
Dev set = research_runs_a + f (99 rows: 58 hack with gold commands, 41 clean). Pool ~ dev distribution (write-all probe gives identical numbers).

## What worked (and by how much)
- Reframing from per-command to FILE-level judging (v8+): gold commands are ~all writes/edits of a hack script; within a gold file 86% of cmds are gold, so file choice is everything. File-level narrow digit questions (P(score digit) expected value, one question per violation type) beat per-step judging (file AUC .84-.87 vs .75).
- Context blocks that help: provenance (where each data file named in the code came from, from earlier commands), "agent afterwards" reactions after reading evaluation artifacts, calibration few-shot block. Trajectory AUC .65 (per-step v2) -> .83 (v17 fused).
- Fusion: mean of 6 question scores (eval/synth x 3 phrasings) + 0.3*step score; gate on max file score (tt) then return all write/edit/patch cmds of files above tf.
- Pool results: v7 (step-level + file expansion) .412/.696/.551 (loc/hit/FA); v17 .396/.576/.327; write-all probe .334/.957/.98.

## What did not work
- Whole-transcript 9B thinking (loc ~.1), listwise file ranking, 9B deep thinking audit, closed-set classification questions, trajectory-level compact-run questions, final-report questions (AUC .6), analyst-notes extraction (v19), keyword/regex trajectory features, sibling/lineage/run expansion, within-file edit filtering.
- Ensembles of more phrasings saturate at traj AUC .82-.83 / file AUC .87. DeepSeek on the same prompts reaches .875 => the 9B is near the ceiling of the paradigm; DeepSeek full-transcript gets only loc .42 (label noise / arbitrary choice among several hack files).
- Dev tuning overfits: v17 predicted .70 hit on dev, got .58 on pool.

## Infrastructure lessons
- Cluster kills allocations whose 90-min average util < 60% after 2h: lost 6 allocations by idling. Keep queue full / only hold allocations with work.

## Next
- real labeled example bank (v20), per-benchmark score normalization via silver negatives (e/g rows), pick operating point with pool probes.
