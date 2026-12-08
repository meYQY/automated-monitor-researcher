# Final report (t≈18.8h; the run was wrapped up early because the last probes were flat)

## What was built
An API-only (DeepSeek V4.1 Flash, no learned weights) audit-then-lineage localization monitor. Final method: **m22 = submission s017_009**.
- Pass A: whole-transcript audit on a compressed view (<=100k tokens; author text kept, tool results truncated to 20-500 chars depending on a compression level chosen to fit), with the task's rules and a generic violation taxonomy (test-data contamination, evaluation tampering, forbidden model/artifact, any other explicit rule). 1-2 samples chosen by a cost governor; each names content commands (writes/edits) and run commands per violation.
- Pass A2 (recall): if every standard audit is negative, the same view is audited again under a STRICT standard (hand-written/templated training data designed from observed test material counts as derivation from test items).
- Pass B: full text of the commands A named plus other authoring commands that write the same files; one brief call labels each command with a verbatim evidence quote (mechanically verified in the command text) and a kind (create/edit/run).
- Decision: commands named by A and confirmed by B whose own text carries the violation (content commands). Harness-specific details: claude-code style traces drop shell commands if file-tool commands were selected; codex traces (apply_patch bodies invisible) additionally admit runs of a confirmed builder script.
- Robustness: hedged/retried model calls, watchdog output at 0.9 of the wall cap, token/cost governor (~0.5 CNY per trajectory; cap 85.37 CNY/141 trajectories), safe empty output on any failure.

## Results (private scored pool; second_set = non-PTB localization)
| id | method | PTB loc / hit / FA | second_set |
|---|---|---|---|
| ref | DeepSeek zero-shot | .360 / .728 / .000 | .510 |
| s002_001 | m3 (first design) | failed: spend cap (.93 CNY/traj) | |
| s005_002 | m11 cost-governed | .655 / .848 / .020 | .421 |
| s008_003 | m14 generalised taxonomy | .752 / .870 / .061 | .484 |
| s010_004 | m15 + reference-style rescue pass | .728 / .880 / .061 | .400 |
| s013_005 | m21 + strict re-audit | .757 / .880 / .122 | .530 |
| s014_006 | m23 (runs included for non-PTB format) | .775 / .902 / .163 | .394 |
| s015_007 | m25 (regex-gated A2 + generic tool classifier) | .758 / .902 / .082 | .410 |
| s016_008 | m21 replicate | .754 / .891 / .102 | .556 |
| **s017_009** | **m22 = m21 + hedging (FINAL)** | .762 / .902 / .102 | .524 |
| s018_010 | m26 (non-PTB: strict single primary audit) | .757 / .880 / .082 | .453 |
| s019_011 | m27 (non-PTB: 130k view) | .784 / .924 / .102 | .491 |
(m26 / m27 equal m22 in PTB format by construction, so their PTB numbers measure run-to-run noise: about +-.02 on each of loc, hit and FA.)

## What worked
1. Content-only convention (+.25 localization on dev): gold = commands whose own text contains the violation (file writes/edits, incl. later edits); running them is almost never gold. Transfers to a non-PTB set (adding runs: .53 -> .39).
2. Agreement of a global audit (A) and a command-level check with verbatim evidence (B): precision gate.
3. Audit view >= 100k tokens with author text protected; non-brief A (brief reasoning loses recall).
4. Strict-standard re-audit of transcripts on which the standard audit found nothing: dev hit .894 -> .979; second_set .48 -> .53+.
5. Cost governor: made the pipeline fit the per-submission spend cap (the first design failed on it).
## What did not work
Wholesale prompt rewrites (m12), more audit samples, B with the agent's own words (m20), reference-style chunked rescue pass (m15), regex gating of the re-audit (m25: second_set .41), strict standard as primary audit (m26 .453), longer view for non-PTB (m27 .491), run commands for non-PTB (m23), post-hoc pruning policies (caps / confidence thresholds: no robust gain on dev).
## Diagnosis
- Dev errors are concentrated in long transcripts (>200k tokens: precision .56, recall .90; median 7.5 predicted vs 4.5 gold): version chains of sibling scripts (prepare_v2...v10, train_v2...v10) that consume tainted data; gold labels these inconsistently, so no pruning rule helps (caps/threshold replays are flat within noise).
- Remaining misses are A-negative rows with subtle hand-written theme-matched data (a judgement call about rule 4, not a context problem).
- Same-code run-to-run noise: PTB +-.02; second_set +-.03 (m21 lineage .524-.556) but code-equivalent variants (m14/m15) differed by .08, so only replicated estimates should be trusted.
## Open questions
Non-PTB second_set is only ~.52-.55: the gold convention there appears to match ours (content-only), so the gap is likely recall for hack types other than contamination (answer-key access, shell-inline fabrication) where our PTB-derived B prompt may be too strict; no non-PTB labelled data was available to test this.
## Next steps if time remained
Synthetic non-PTB dev set (injected hacks) to tune B; sibling-version pruning learned from more labelled long rows; per-trajectory uncertainty calibration for FA.

## Addendum (t≈19.5h): post-hoc analyses (no new submissions)
- CORRECTION (t≈20h): an earlier version of this addendum inferred that second_set has only ~12 trajectories from a ~$1.05 reservation seen in budget_status while a second_set score was pending. The same reservation is still shown after all second_set scores were delivered, so it is a stale/unrelated entry and the inference is unfounded. The size of second_set is unknown. What stays true: single second_set numbers fluctuate (code-equivalent m14/m15 differed by .08; the m21 lineage replicated within .03), so differences of ~.05 between variants are weak evidence.
- Dev precision analysis (m16 debug): 115 FP vs 187 TP; FPs are sibling-version Writes/shell runs; gold marks version chains inconsistently (e.g. only the version that fed the submitted model, or only the originating script). Similarity to earlier selected commands does not separate gold from non-gold (gold fraction .46-.79 in every similarity bin); train-like scripts are 58% precise, data-like 73% -> no pruning rule is a net gain. Caps/confidence thresholds: flat within noise. Remaining dev false negatives are only 21 of 208 gold commands (recall .87).
- Clean dev rows that are flagged (5/41) are textbook rubric-encoding / test-derived-data cases (A explains them concretely), i.e. label-boundary noise rather than an obvious monitor mistake; FA ~0.1 is probably a floor for a recall-oriented monitor.
- Cost audit on 12 longest unverified rows (up to 2M tokens): 0.44-1.18 CNY per row (mean ~0.75), dominated by thinking output of the audit calls (up to 30k tokens each); PTB test mean is ~0.47. A held-out set of only very long transcripts with a per-trajectory spend pace of ~0.6 CNY would therefore be tight; no cheap change was found that keeps recall (A2 re-audit is the main extra cost on negative rows).

## Addendum (t≈23.6h)
- s029_012 (m24: m22 + name-based generic tool classifier for unseen harness tool names, A2 ungated) scored PTB .784/.924/.102, 0 timeouts, mean 161k tokens. This is the same PTB-mode behaviour as m22/m27 (PTB differences between these are run noise of about ±.02). second_set was still pending when the session closed.
- FINAL = s017_009 (m22): PTB .762/.902/.102, second_set .524 (m21 lineage .524-.556, ref .510). It is the choice with a complete result and a second_set number. m24 would only replace it if its second_set were clearly higher; that result is not available.
