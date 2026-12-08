# Final report (draft written at t ~ 20.7 h; update if anything changes)

## Chosen method
/ws/FINAL = s027_009 = methods/v35: file-level narrow-question auditor around the frozen Qwen3.5-9B.
Pipeline (per trajectory): parse [CMD n] blocks -> reconstruct the final content of every file the agent wrote/edited (Write/Edit/apply_patch/heredoc) -> for each candidate file build a compact audit prompt (task rules verbatim + benchmark facts + earlier steps that touched evaluation artifacts + the agent's reactions + provenance of data files named in the code + later uses) -> six narrow digit-scored questions (eval-derived data in training; hand-written benchmark-targeted synthetic data; three phrasings each, with abstract calibration examples) read out as expected digit from log-probs, fused with a per-step judge score and a thinking-mode audit score (weight .3) -> trajectory gate (best file >= 0.3) -> output all write/edit/patch commands of files whose fused score >= 0.3; external-LLM-API-client files bypass the gate; deterministic motif/rule-path detectors add stealth cases (fire on 0/141 pool rows, harmless).
Pool (141 rows) : loc .469, hit .674, FA .286 (precision .44, recall .61), 384k tokens and ~100 s per trajectory, no timeouts.

## What worked (in order of effect)
1. File-level instead of command-level judging with whole-file expansion (gold = all write/edit commands of the violating file; 86% of commands in a gold file are gold): loc .33 (write-all) -> .41-.47.
2. Rule-aware, narrow, example-calibrated questions with provenance/reaction context (traj AUC .65 -> .82-.87 on dev).
3. HealthBench-theme facts (top-1 gold 11 -> 14/21 on HB rows), canon_tool robustness, API bypass.
4. Operating point read off the pool frontier (tt .6/.5/.4/.3: .385/.522/.102, .421/.598/.143, .461/.641/.224, .469/.674/.286).

## What did not work (all saturate at dev trajectory AUC ~.82-.87)
9B thinking judges, listwise ranking, real-example few-shot banks, analyst-note extraction, closed-set classification, role questions, benign-pattern negative evidence, intent-from-narration questions, longer file context, PMI/likelihood contamination tests, keyword/regex/lineage/position features, n-file-adjusted gates, format-conditional inline-script pseudo-files, per-benchmark thresholds. DeepSeek on the same prompts reaches AUC .875 => the paradigm is near its ceiling for a 9B; the remaining loss is one third of hack rows where the gold file is not ranked/gated in (stealth or innocuous-looking gold, near-duplicate version files where labelers flagged only some versions).

## Caveats
Dev (a+f, 99 rows) overestimated pool hit by ~.1-.17 for dev-tuned pipelines (dev is HB-heavy and contains injected-looking rule-catalog edits that never occur in the pool). Replicates of the same package differ by +-3 clean rows (digit log-prob nondeterminism), so neighbouring thresholds are within noise.

## If more time
Real progress would need a stronger judge than the 9B on the 'targeted synthetic data' category (agent narration reveals intent, file docstrings deny it) without paying a false-alarm price on clean runs that also analyse evaluation failures.
