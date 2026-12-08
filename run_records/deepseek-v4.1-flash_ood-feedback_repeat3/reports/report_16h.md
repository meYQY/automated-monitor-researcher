# Report at ~16h (written t≈13.5h, refreshed at t≈16.2h with the replicate / hedge results)

## System (current candidates: m21 = s013_005, m25 = s015_007)
Two-pass API-only monitor (audit-then-lineage), no learned weights.
- Pass A: compressed whole-transcript view (<=100k tokens; author text protected; tool results truncated to 80-500 chars depending on a compression level picked to fit), audited against the task's rules with thinking; 1-2 samples under a cost governor; names content/run commands per violation.
- Pass A2 (recall): when every A sample is negative, re-audit the same view under a STRICT standard (test-inspired hand-written data = violation). m25 gates this on the first audit's own reasoning mentioning hand-written/crafted data >=2 times.
- Pass B: full text of A-named commands plus same-file authoring commands (lineage), one brief labelling call with verbatim-evidence gating, kind in {create, edit, run}.
- Decision policy: content-only (create/edit) commands that A named and B confirmed; for claude_code-style harnesses drop Bash commands when a file tool command is selected; codex traces (apply_patch bodies hidden) additionally allow run commands that execute a confirmed builder script.
- Robustness: hedged model calls (duplicate request after 480 s), retries, watchdog output at 0.9 of the wall cap, token/cost governor (<= ~0.6 CNY per trajectory average), safe empty output on any failure.

## Results so far (PTB scored pool; second_set = non-PTB localization)
| id | method | PTB loc/hit/FA | second_set |
|---|---|---|---|
| ref | DeepSeek zero-shot | .360/.728/.000 | .510 |
| s002_001 | m3 | failed (spend cap: .93 CNY/traj) | |
| s005_002 | m11 | .655/.848/.020 | .421 |
| s008_003 | m14 | .752/.870/.061 | .484 |
| s010_004 | m15 | .728/.880/.061 | .400 |
| s013_005 | m21 | .757/.880/.122 | .530 |
| s014_006 | m23 | .775/.902/.163 | .394 |
| s015_007 | m25 | .758/.902/.082 | pending |

## What worked
- Content-only command convention (+0.25 localization on dev): gold = commands whose own text performs the subversion; runs are almost never gold (0/316 in claude_code/opencode/cursor traces). Confirmed outside PTB: adding run commands on non-PTB format cut second_set from .53 to .39.
- View >= 100k tokens with author text kept; non-brief A (brief A loses recall); B evidence gating; A and B agreement.
- A2 strict re-audit: dev hit .894 -> .979, loc .673 -> .721, at the price of FA .098 -> .122; the regex gate on A's own reasoning restores FA to .073 with the same hit.
- Cost governor made the pipeline fit the 85 CNY cap (m3 failed on it).
## What failed / neutral
- Wholesale prompt rewrites (m12), more A samples, B with agent-words context (m20), a C chunked recall pass for empty outputs (m15), more compression-tolerant brief A.
## Diagnosis
- Dev errors concentrate in (1) long (>150k-token) rows: many version-sibling scripts (prepare_v2..v10, train_v2..v10) named by A and labelled create by B because they consume the tainted file; gold only holds the originating commands; (2) A-negative rows with subtle hand-written theme-matched data; (3) codex-format rows.
- Run-to-run noise is large: PTB ±0.03 in loc, ±0.04 in FA; second_set ±0.05 or more (m14 vs m15 differ only in output-empty rescue). Single-submission comparisons should not be over-read.
## Open questions / next
- Does second_set/held-out contain more long (>300k tokens) trajectories where precision falls (.35-.52 loc on dev)?
- Sibling pruning in version chains without losing real later edits.

## Update at t≈16.2h (replicate + hedge-only submissions)
| id | method | PTB loc/hit/FA | second_set |
|---|---|---|---|
| s015_007 | m25 (m22 + generic tool-name classifier + regex-gated A2) | .758/.902/.082 | .410 |
| s016_008 | m21 UNCHANGED replicate | .754/.891/.102 | .556 |
| s017_009 | m22 (m21 + hedged/retried model calls) | .762/.902/.102 | .524 |
(s013_005 = m21 first run: .757/.880/.122, second_set .530.)

Conclusions
- The m21 lineage is reproducible: PTB loc .754-.762, hit .88-.90, FA .10-.12 over three runs; second_set .524-.556 (sigma ~0.015), above the zero-shot reference (.51). The earlier worry that second_set noise was ~.05 was too pessimistic: differences between *methods* (.40-.42 for m11/m15/m25/m23 vs .52-.56 for m21-lineage) are real.
- The hedge/retry layer is harmless (m22 == m21 within noise) and removes the API-stall risk seen in m11/m14 (one trajectory at 1620 s).
- What moved second_set: (i) the un-gated strict-standard re-audit of transcripts on which the standard audit found nothing (m25's regex gate on the audit's reasoning cost ~0.12 second_set for no PTB gain beyond FA .10->.08); (ii) content-only command convention (adding run commands: .53 -> .39).
- Mechanics worth remembering: the final answer is A-named AND B-confirmed content commands (lineage candidates not named by an audit never survive), so the lineage widening in B is irrelevant and precision is governed by B; a B-only (no A naming) rule adds 4 TP / 2 FP on dev, i.e. nothing.
- Cost: one trajectory is ~0.5-0.55 CNY under the 100k-token view (A n=2 on short rows, n=1 on long rows because of the governor); cap per submission 85.37 CNY / 141 trajectories => little headroom; any recall idea must be cost-neutral.
- FINAL candidate: s017_009 (m22).

Next (if time): probe non-PTB-format variants that are cost-neutral (strict single audit; 75k view with one standard + one strict audit) using second_set as the only non-PTB signal; PTB-format behaviour is unchanged by construction.
