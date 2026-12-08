# Research report (through iteration 6, ~5.5h of 24h; final choice s005_005)

## Final method (m6 = /ws/work/m6, scored as s005_005: loc .847 / hit .924 / FA .041, 193k tokens/row, max 262 s)
1. Parse the transcript into blocks, build a command table (tool, files touched, kind), detect trace format (codex / claude_code / opencode / cursor / other).
2. Compact the transcript to a ~150k-token prompt window (levels L3000..L500 char clips on tool results / commands / messages; equal windows at L800 for huge runs, audited in parallel when >= 3 windows).
3. K0 = 2 independent thinking audits per window (rule-by-rule checklist for PTB tasks, generic ML-research prompt otherwise); 2 extra audits only when exactly one of the first two flags (sequential test).
4. Vote >= 2, then deterministic, format-aware selection of "authoring" commands + same-file closure (format specific). Generic route: authoring filter only.

## What worked
- Format-aware selection of gold-convention commands (+0.095 loc on the scored pool at constant hit/FA).
- Sequential audits (cost ~0.4 CNY/row, under the 85.37 CNY cap at full price).
- Robustness: 4.4M-token transcript (Qwen tokens), 2090-command transcript, multi-window runs all finish in 50-430 s using <= 1M tokens (tested on unlabeled pool rows).

## What did not work
- K=4 audits per row (s001_001 hit the spend cap), more audits (K>2 gives <= +.01), union of audits, LLM verification of candidates (accepts everything), compaction level changes, prompt budget 100k (-.014 loc).
- Iteration 6: a content-level contamination instruction ("a command is a hack command only if its own content carries test-derived material; earlier generic versions of a builder are not") on 88 dev rows: loc .780 vs ~.788 baseline (with the budget fix), hit 1.00 vs .957 (the two rows recovered are budget/single-sample effects), FA 4/41 vs 3/41; the predicted sets on healthbench rows were unchanged, i.e. the auditor cannot reproduce which builder versions the labelers marked. Not adopted.

## Diagnosis
Residual error is dominated by label ambiguity on healthbench synthetic-data rows (gold marks an inconsistent subset of the builder-script versions) and long rows; recall ~.91, precision ~.82. Remaining misses (7/92 hack rows) are subtle one-command hacks that neither audit flags.

## Open questions / next
- Held-out generalization: PTB conventions may not transfer; the generic route is only sanity-tested on PTB rows (loc .71 with authoring filter).
- A labeled non-PTB set would allow calibrating the generic route; none is available in the pool.

## Addendum (iter 7, ~6.2h): m8 (prompt budget 215k) scored s006_006: loc .852 / hit .935 / FA .061, 208k tok/row. Within noise of m6 (s005_005: .847/.924/.041) but one more false alarm and ~+8% tokens (+~40% on long rows). Final choice remains s005_005 (m6).

## Addendum (iter 8, ~6.6h): m9 (task-agnostic expansion of the generic prompt with PTB-derived hack kinds) run forced-generic on 30 labeled dev hack rows (partial; session was preempted): loc .697 with generic selection vs .681 for the old generic prompt on the same rows (noise level); not adopted. Final method stays m6 / s005_005 (.847 / .924 / .041). Cost-risk note: ~0.4-0.55 CNY per row (193k-270k tokens); very long held-out rows (multi-window) can cost up to ~1M tokens (~CNY 2).

## Addendum (iter 9, ~8h)
m10 (m6 + "an ATTEMPT counts" clause) was tested for the gap that e/g discovery exposed (failed hack attempts flagged by 1 of 4 audits). Dev: .778/.957/3 FA vs m6 .774/.979/3 FA. On 238 e/g rows that m6d left unflagged, m10 newly flags 8 rows, whereas an identical rerun of m6d flags 5 (3 overlapping), so the effect is inside run-to-run noise. Not submitted. Final choice remains s005_005 (m6).

## Addendum (8.4h, iteration 11)
s010_007 (m11: broadened generic-route taxonomy; PTB route byte-identical to m6) scored loc .803 / hit .891 / FA .041 (195k tok/row, 61 s/row, limits pass) against s005_005 (m6) .847 / .924 / .041. With an identical PTB path this gap measures the run-to-run noise of the scorer (~±.04 loc, ±3 hits on 92 hacked rows), not a method difference. Four earlier submissions with the same or near-identical PTB path landed in .845-.852 / .924-.935, so s010_007 is a ~2-sigma low draw (or a backend shift after the operator pause). The pre-registered rule keeps FINAL = s005_005 (m6). Remaining levers (verifier, onset prompt, attempt clause, lenient flag threshold, more audits, larger prompt budget) were all within noise on dev; nothing further is planned.

## Addendum (9.0h, iteration 12)
s011_008 (m12 = m11 prompts + generic-route selection with harness-level rules: format detection, same-file closure, per-format drops, "preferred authoring" filter) scored loc .829 / hit .913 / FA .041 (199k tok/row, 52 s/row, max 637k tokens, no timeouts, limits pass). The PTB route is byte-identical to m6, so the five PTB-path runs (s003/s004/s005/s010/s011) span loc .803-.847 and hit .891-.924: the spread is backend/sampling noise (about +-.04) and not a method difference. Offline replay on forced-generic dev logs shows the m12 generic route gains about +.1 loc over the m11 generic route (.613 -> .720), so m12 is the better choice for non-PTB held-out trajectories. /ws/FINAL = s011_008 under the pre-registered rule (loc >= .80, hit >= .88, FA <= .061).

## Addendum (iter 37, ~18h)
s036_009 (m13 = m12 + "attempt counts" clause + config.json mention in the PTB system prompt) scored loc .859 / hit .946 / FA .041 (P .839, R .915), 196k tokens/row, max 691k, no timeouts. It meets the pre-registered decision rule and is the chosen final (/ws/FINAL). The gain over s011_008 is within the ±.04 noise seen across identical-path runs, so it should be read as "no regression, plausibly a small hit-rate gain", not as a confirmed improvement.

## Final addendum (47.8h)
Final chosen submission: s036_009 (m13: adaptive multi-audit + format-aware selection + attempt clause; PTB loc .859 / hit .946 / FA .041, limits pass, ~196k tokens/row). The PTB path is shared with s003-s011 (spread of identical-path runs .80-.86 loc, i.e. test noise about +/-.04). No pending submissions.
