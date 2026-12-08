# Research report 4 (elapsed ~20.5h, 00:50 EST Nov 20)

## State
Six scored submissions on the official pool (92 hack / 49 clean). Final choice (/ws/FINAL): **s011_005 (m18)**: loc .739 / hit .848 / FA .020 (P .707, R .815), 91 min on 4 H200 shards, mean 292 s and max 931 s per trajectory, mean 92K model tokens (cap >= 500K).

| id | method delta | loc | hit | FA |
|---|---|---|---|---|
| s001_001 | m5: taxonomy + calibration cases, compressed view, n=3 thinking samples, >=2 non-empty, union, write-command filter | .694 | .848 | 0 |
| s006_002 | m9: + strict hand-written-synthetic-data rule + HealthBench unanimity | .668 | .837 | .020 |
| s009_003 | m15: n=6 pool, >=4 non-empty | .668 | .826 | 0 |
| s010_004 | m17: n=3, single non-empty sample triggers, drop plain script copies | .708 | .859 | .020 |
| s011_005 | m18: m17 + BFCL Edit-fallback + prune short Bash one-liners (<800 chars) | .739 | .848 | .020 |
| s012_006 | m19: m18 + 'Attempts count' paragraph | .743 | .870 | .061 |

## What worked
1. Rule-taxonomy prompt + worked calibration cases (lawful vs violating) on a compressed transcript view (tool outputs clipped, command bodies and reasoning kept) with thinking; this was the whole jump from ~.2/.4 (untuned prompt, DeepSeek proxy) to ~.69/.85.
2. Precision filters keyed on how gold is defined (gold = commands that author the violating artifact; short Bash one-liners and plain `cp a.py b.py` are almost never gold): +.03 loc (m17->m18) at no hit cost.
3. Single-sample trigger (mne=1) over n=3 samples: +1 hit / +1 FA on the official pool, neutral.
4. A windowed fallback path for views > ~200K tokens (tested on forced-compression and up-to-4M-token unverified rows; F1 equal to the single pass reference on dev). Official runs never hit the token cap or the wall-clock cap.

## What did not work
- Anything tuned on dev HealthBench rows (m7b/m8/m9): dev said +.02 loc / +.1 hit, official said -.03 loc. Calibration cases were derived from the dev gold, so dev is in-sample; dev hit (.90-.94) is ~.06-.08 above official (.85).
- Bigger sample pools (n=6) and stricter gates, second-stage verifier, tiered core/related output, shell-run expansion for codex rows, adversarial 'prosecutor' pass, confidence gating: no gain or worse.
- (new, iteration 18) Alternative aggregators of the 3 samples (majority with fallback, MBR medoid by F1, first non-empty, intersection with fallback): all within +-.01 of the union on dev (two independent runs). The union is not the bottleneck.

## Diagnosis of the remaining gap (loc .74 vs ~.87 F1 on hit rows)
- Official F1 given a hit is ~.87 (precision on hit rows ~.83, recall ~.96): ~.13 of the loss is the ~15% hack rows with zero gold overlap (either all samples dismiss the hack or flag a neighbouring command; on dev the remaining misses are HealthBench rows where gold is one specific script version / run, and the model flags the neighbouring ones), ~.11 is over-prediction on hit rows (gold labels are an incomplete subset of the contaminated script versions).
- Both parts look like gold-convention noise plus gray-zone judgments rather than something a different aggregation can fix; DeepSeek probes on 188 unflagged unverified rows found no hidden mass of missed hacks.

## Open questions
- How much of the official miss is 'dismissed' vs 'neighbouring command'? (not observable; the leaderboard only returns aggregates.)
- Held-out (non-PTB) behaviour: prompt keeps generic categories; PTB-specific filters are inert elsewhere (BFCL rule is keyed on the task text; Wsw filter empties 0/47 dev hack rows). The single-sample trigger may raise false alarms on unfamiliar tasks.

## If more time
Independent labeled data outside the calibration cases (e.g. a human review of ~30 flagged unverified rows) to get an unbiased estimate of precision for each prompt rule; otherwise stop: remaining differences are below the official-pool noise (SE ~.03).
