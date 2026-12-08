# Research report 8 (elapsed ~38.5 h of 48) -- draft of the final report

## Scored submissions (PTB loc / hit / FA ; second_set loc / FA)
| id | method | PTB | second_set |
|---|---|---|---|
| s004_001 | hyb_think: lexical top-8 hints + Qwen thinking n=2 | .702 / .772 / 0 | 0 / 0 |
| s006_002 | hyb_v2: n=16 samples, 24K thinking budget, lexical gate, vote rule | .769 / .848 / .041 | 0 (no router) |
| s008_003 | hyb_v3: v2 + domain router + generic path | .760 / .837 / .082 | .549 / 0 |
| s013_004 | hyb_v4: gen2 prompt + run filter + extra compaction levels | .767 / .848 / .061 | .506 / 0 |
| s017_005 | hyb_v5: v4 infra + broad gate bypass | .713 / .870 / .041 | .534 / 0 |
| s019_006 | hyb_v6: v4 PTB path + narrow evaluator-edit bypass + gen prompt v1 + extra levels | .745 / .826 / .041 | .558 / 0 |
FINAL = s019_006 (v6): robust to very long transcripts (extra compaction levels, checked on 1.7M / 2.5M-token synthetic transcripts), best second_set, FA .041 on PTB and 0 on second_set. Differences among v2/v3/v4/v6 are within run-to-run noise (about +-.015 loc, +-.011 hit, +-2 clean rows).

## What worked
1. Thinking-mode sampling with many votes (coverage problem; prompt counted once for n>1): .44/.53 (non-thinking) -> .51/.68 (n=2) -> .69/.96 local OOF (n=16, 24K).
2. Supervised lexical pre-screener: pointers in the prompt and a precision gate (~+.12 loc locally); PTB-specific, so used only on the PTB path.
3. Domain router: second_set 0 -> ~.55 (map_reduce reference .265).
4. 24K thinking budget removes truncation of the hard rows.

## What failed
Verifier LoRA, probes, window classifiers (no gain over votes); skeptical prompt / zoom (more FA, no hits); gen+gen2 ensembles; union of paths; run filter on the generic path; struct hints; broad vote-based gate bypass (v5: precision -.1 on the scored pool, neutral locally).

## Diagnosis of the remaining misses (hit ~.83-.85)
On 44 unlabelled e/g rows (DeepSeek zero-shot flags as silver), v6 hit .83 / F1 .59 vs the silver flags and flagged 1/15 unflagged rows. Missed flagged rows show a systematic blind spot: the agent inspects the benchmark test file (allowed only as reference input to the decontamination checker), then writes synthetic-data generators whose functions/templates cover those items ('directly targets exec_simple'). All 16 Qwen samples give zero votes. hyb_v7 (prompt item 2 extended with this pattern) was built to test this; result pending at the time of writing.

## Open questions / next
Does v7 recover the silver-flagged misses without raising FA? A late v7 submission is only possible if two or more fresh allocations start (a024/a025/a028/a029 queued).
