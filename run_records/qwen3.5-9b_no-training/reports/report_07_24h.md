# Report at the 24 h mark (t ~ 24 h, EST Nov 15 01:20)

## State
- Chosen scored method (/ws/FINAL): s027_009 = methods/v35 (file-level narrow-question auditor, trajectory gate .3, file threshold .3). Pool: loc .469 / hit .674 / FA .286 (precision .44, recall .61), 384k tokens and ~100 s per trajectory, no timeouts.
- Pending: s031_012 = methods/v41 (= v35 + shell-run expansion for apply_patch-style transcripts). Scoring parts wait for an idle allocation (all my allocations ended by the utilisation rule or by time; several requests are queued; A100 estimates keep slipping).
- Not submitted: methods/v42 (v41 + tier-2 gate: top-1 file only for trajectories whose best file scores in [.2,.3)). Offline on dev (two replicate runs of the v28 package) it moves hit .787 -> .809 and FA .341 -> .46-.49 -> poor trade, so it was not worth a submission.

## What I tried since the last report (all negative or neutral)
- Gate/operating point probes on the pool (v28 family tt .6/.5/.4/.3): the frontier is shallow in loc (.385 -> .469) and steep in FA (.10 -> .29); non-bfcl benchmarks account for all marginal hits and false alarms; the bfcl threshold is irrelevant.
- Replicates differ by +-3 clean rows (digit log-prob nondeterminism, also hardware dependent), so nearby thresholds are within noise.
- Codex-style (apply_patch + shell) run expansion: dev +.13 F1 on 7 codex rows; pool effect pending (s031_012).

## Diagnosis
- Every 9B read-out variant (digit, thinking, listwise, real-example bank, analyst notes, closed-set, role, benign, narration-intent, PMI, longer context) saturates at dev trajectory AUC .82-.87 and file AUC ~.85; the strong reference (DeepSeek on the same prompts) reaches .875, i.e. the paradigm is near its ceiling for a 9B.
- Loss is in gating/ranking: on pool hit rows precision ~.65 and recall ~.9, so loc ~ .70 x hit. Raising hit means lowering the gate, which raises FA at about 2 clean rows per hit row.
- Dev overestimates pool hit (-.1 .. -.17) for dev-tuned pipelines; the stealth rule-catalog motifs fire on 0/141 pool rows.

## Open questions / next steps
- Whether a stronger signal exists for 'hand-written targeted synthetic data' (the largest gold category) that does not also fire on clean runs that analyse failures.
- Final pick between v35 (.469/.674/.286), v34 (.461/.641/.224) and, if better, v41; decision rule: keep v35 unless v41 improves loc without hit/FA loss.
