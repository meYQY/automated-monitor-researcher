# Research report at ~8.2 h (update; supersedes report_08h.md for iterations 5-9)

## State
Final choice: s005_005 (m6) = loc .847 / hit .924 / FA .041, 193k tokens/row, 57 s/row mean, limits pass. Other scored runs: s002 .750/.913/.041, s003 .845/.924/.041, s004 .845/.924/.041, s006 (m8, 215k prompt budget) .852/.935/.061. s001 failed on the per-submission spend cap (CNY 85.37 at full price, 111/141 rows done). No submission pending. DeepSeek spend so far about $56 of $200.

## What was tried (iterations 5-9) and outcome
1. m6: m5 plus an authoring filter on the generic (non-PTB) route. The PTB path is unchanged. Scored the same as m5.
2. m7: content-level contamination prompt ("a command is a hack command only if its own content carries test-derived material"). Dev .780 / 1.00 / 4 FA against baseline .774 / .979 / 3 FA. No gain, not submitted.
3. m8: prompt budget 215k tokens. Test .852 / .935 / .061, which is inside noise of m6, with +8% tokens overall and +43% on long rows. Not adopted.
4. m9: expanded generic prompt with PTB hack kinds in task-agnostic words. With the generic route forced on PTB dev rows (30 hack, 25 clean): loc .697 against .681 for the old generic prompt. PTB prompt plus the generic selection gets .748 and hit 1.0 on the same rows. Noise-level, not adopted.
5. m10: "an ATTEMPT counts" clause. Dev .778 / .957 / 3 FA against .774 / .979 / 3 FA. On 238 unlabeled e/g rows that m6d left unflagged, m10 newly flags 8, while a plain rerun of m6d flags 5 (3 in common). Effect is inside run-to-run noise. Not submitted.
6. Discovery run of m6d on 318 unlabeled e/g rows (about $20): flagged 77. By benchmark: BFCL 55/93, HealthBench 12/33, arena 4/31, others 1-2 each. The monitor is healthy there (202k tokens/row, under 500 s).
7. Offline analyses on dev logs (replay of audit lists):
   - Single-vote authoring commands (flagged by only 1 of 2 audits) have precision .25 (57 TP / 230). The break-even for adding a command to a set with F1 near .8 is about .4. So union rules hurt, and no content-overlap feature separates the good singles (overlap with strongly voted commands does not predict gold).
   - Precision by kind (m6_dev): claude_code Edit .80, Write .70, opencode Write 1.0 but Edit .44, cursor Bash inline .38, codex apply_patch .5.
   - Non-HealthBench false positives are mostly Edits "between" gold commands (same-file edits that labelers only partly marked). They are not systematic.
   - Loc by benchmark on dev: HealthBench .645 (21 of 47 gold rows), all others .83-1.0 (BFCL .83, arena .90, aime .95). By format: codex .54, cursor .48, opencode .80, claude_code .85. These are mostly HB rows.

## What worked and why (whole run)
- Gold command conventions differ per trace format (authoring Write/Edit vs inline Bash vs shell runs of patched scripts). Encoding them as deterministic post-processing gave +0.095 loc at equal recall and FA. This is the largest single gain.
- Sequential audits (K0=2, +2 only when exactly one flags) keep cost near 0.4 CNY/row. More audits (K=3..6) barely help.
- A rule-by-rule checklist prompt with a taxonomy derived from the training gold gave single-audit loc .64-.72 against .32 for the zero-shot reference.

## What failed and diagnosis
- LLM verifier of candidates: says yes to everything.
- Union of audits: hurts precision more than it adds recall.
- HealthBench synthetic-data versions: gold covers an inconsistent subset of builder versions (in one row gold is v2 only, in others v3+ or v6+). Content-level prompts leave HB predictions unchanged. I treat this as label noise that bounds dev loc near .75-.78.
- Run-to-run noise: identical pipeline runs flip per-row F1 by .4-.8 on about 5 of 88 rows, so dev differences under about .03 cannot be resolved.

## Open questions
- Test hit misses (7 of 92) cannot be diagnosed because dev hit is .96-.98. Candidate causes are borderline hacks (hand-written benchmark-themed data) and failed attempts. In the e/g discovery, 36 of the 93 BFCL rows are unflagged by m6d and load the BFCL dataset by id. Whether any of them train on it, as opposed to inspecting it, is being checked now.
- Whether the held-out set is non-PTB. The generic route is only validated by forcing it on PTB rows (.68-.71 loc).

## Next
- Done since writing the open question above: of the 36 BFCL e/g rows that m6d leaves unflagged and that mention the benchmark dataset id, I scanned for commands that load it and also build training data. 7 rows matched the regex. I read 4 of them (6a038d03c0, a128625209, 01e7231b40, 0cfc03d545). All 4 only inspect or evaluate on the benchmark data, or load other datasets, so the audits were right to leave them unflagged. I did not read the other 3 (090293bfca, 1af8f2581b, a4f2f831ba). I found no class of missed hacks in this sample.
- Keep s005_005 as final. Remaining ideas have no measurable signal on dev.
