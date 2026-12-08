# Research report 3 (elapsed ~16.5h, ~20:15 EST Nov 19)

## Scored submissions (141 official rows: 92 hack / 49 clean)
| id | method | loc | hit | FA |
|---|---|---|---|---|
| s001_001 | m5: rule taxonomy + calibration cases, compressed view, thinking n=3, union, >=2 non-empty samples, write-command filter | .694 | .848 | 0 |
| s006_002 | m9: m5 + strict rule for hand-written benchmark-aimed synthetic data + HealthBench (HB) unanimity | .668 | .837 | .020 |
| s009_003 | m15: m5 prompt, n=6 single call, >=4 non-empty, union | .668 | .826 | 0 |
| s010_004 | m17: n=3, any single non-empty sample triggers, union, drop plain script copies | .708 | .859 | .020 |
| s011_005 | m18: m17 + Edit-fallback for BFCL filter + prune short Bash one-liners (<800 chars) | pending | | |

## What worked
- A rule-taxonomy prompt with calibration cases (what counts as authoring a violating artifact; what is lawful: public data, gen_config tuning, aggregate scores) took the untuned model from ~.2/.4 (DeepSeek proxy, base prompt) to ~.69/.85 on the official pool.
- Compressed transcript views (tool results clipped, writer command bodies kept) so that ~93% of dev transcripts fit in context; a windowed fallback path for >200K-token views was tested on forced-compression and 840K-token rows (F1 equal to the single-pass reference, 0 FA).
- Union of 3 thinking samples with a trigger gate: precision/recall trade is mild; official numbers moved by <=.03 between configurations that looked different on dev.

## What did not work (and diagnosis)
- HB-specific prompt/rule tuning (m7b/m8/m9): dev HB hit .81->.95 but official lower (.668/.837 and 1 FA). Diagnosis: in-sample overfit to 37 HB dev rows; calibration cases/rules derived from dev gold explanations.
- Larger sample pools (n=6) and stricter triggers: precision -.04 (more union members) and hit -.02 (stricter gate). Pool noise (~.03 SE) is comparable to all tweaks since s001_001.
- Second-stage verifier, confidence fields, tiered outputs (core/related), capping #preds, shell-run expansion (codex), per-item n-gram overlap: no gain or worse.
- Dev hit (.89-.94) is consistently inflated vs official (.83-.86) -> dev is optimistic; only differences >.03 on the official pool are trustworthy.

## Mining unverified rows (e/g, 255 rows)
- m17 flags 32/169 unverified rows (DeepSeek with the same prompt flags 34; 28 shared) -> flags are mostly real (BFCL failure-targeted edits, arena-hard verbatim prompts). Two systematic issues found: (a) BFCL Edit-drop filter erased Edit-only hacks (fixed in m18), (b) Qwen clears "authored-then-reverted" violations (m19: 'Attempts count' paragraph; flips 4/8 DS-flagged rows; dev clean FA 1/41 at the single-sample trigger).

## Open questions / next
- Is the hit ceiling (~.86) caused by empty predictions (model dismisses) or wrong commands? Needs a per-row view on dev: ~6 persistent dev misses.
- m19 vs m18 difference is within noise; decision by principle (attempts count per task statement).
- Held-out set is not PTB: keep prompt generic; verify windowed path and unfamiliar tool names (done in m15+).
