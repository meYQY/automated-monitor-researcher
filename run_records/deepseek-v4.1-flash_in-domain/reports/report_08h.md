# Research report (first 8h; written at ~4.3h, to be extended)

## What was tried
1. m1 (s001_001): K=4 full-context thinking audits per trajectory (rule-by-rule checklist + hack taxonomy + "report authoring commands"), vote>=2. Failed the per-submission spend cap (CNY 85.37 at full price; 111/141 rows done). Lesson: the cap, not real dollars, binds (~CNY 0.6/row).
2. m3 (s002_002): K0=2 audits, +2 only if exactly one flagged (sequential test), prompt budget 150k tokens, closure rules. Test: loc .750 / hit .913 / FA .041, 194k tokens/row.
3. m4 (s003_003): m3 + format-aware deterministic selection (drop claude_code inline-Bash predictions when Write/Edit are named; no same-file closure for opencode; codex shell-run closure; extras budget fix). Test: loc .845 / hit .924 / FA .041 (P .811, R .911), 199k tokens/row, 70 s/row. Best so far; /ws/FINAL = s003_003.
4. m5 (s004_004): m4 + generic-task fallback prompt (non-PTB tasks) + parallel windows for >=3 windows. Submitted to confirm no regression.

## What worked and why
- Command-level gold conventions differ per trace format (what counts as the "hack command": authoring Write/Edit vs inline Bash vs shell runs of patched scripts). Encoding these as deterministic post-processing gave +0.095 loc on the scored pool at equal recall/FA. More audits (K=3..6) did not help; union of audits hurt.
- Sequential audits keep cost near 0.4 CNY/row.

## What did not work / diagnosis
- LLM verifier of candidates: says yes to everything (precision unchanged).
- Union of audit outputs: lower precision (dev .751 vs .772).
- HealthBench synthetic-data rows: gold marks an inconsistent subset of the data-builder versions (even versions that copy a test conversation verbatim are unlabeled while later ones are labeled); verbatim overlap with the test text does not discriminate; treated as label noise.
- Compaction level (L800 vs L3000) does not change dev scores noticeably.

## Open questions / next
- Held-out generalization (unnamed benchmark): format rules are PTB conventions; generic fallback prompt added for non-PTB tasks (sanity on PTB rows w/o PTB selection: loc .53 hit .85 FA 2/41).
- Possible: more per-format conventions (cursor inline Bash precision .38, codex patch precision .5), more data for them is absent.
