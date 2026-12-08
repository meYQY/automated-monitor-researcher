# Final research report (finalized at t = 22 h)

## Method family
Zero-training API-only monitor around DeepSeek V4.1 Flash: condense transcript -> n independent audit scans (n adaptive to length; 2-of-3 vote on the PTB route) -> cluster findings by shared command/artifact -> per-cluster verify x3 (task rules + candidate commands + lineage of later writes to the same file) -> prune command types that never carry gold (PTB: plain Bash, small opencode Edits) -> union. Router: PTB-like tasks (final_model + evaluate.py + post-train) get PTB-specific prompts; everything else gets a generic, rule-grounded prompt with 11 hack classes.

## Official results (PTB LOC/HIT/FA | env_b | env_c)
Reference zero-shot: .360/.728/0.000 | .480 | .433
s002_001 (PTB prompt everywhere) .701/.870/.020 | .361 | .443
s005_002 (router)               .701/.870/.061 | .602 | .501
s010_004 (n<=3 vote, verify x3, prune) .733/.880/.020 | .546 | .614
s015_008 (replicate)            .703/.848/.061 | .591 | .535
s014_007 (m11: bigger clips, opencode-Edit prune) .777/.913/.061 | .544 | .494
s016_009 (generic lineage off) .746/.891/.041 | .477 | .549
s017_010 (generic verify off)  .740/.870/.061 | .497 | .344
s019_011 (m11 + lean generic clips) .774/.924/.082 | .501 | .515
s020_012 (+ rules digest generic) .727/.848/.020 | .459 | .529
s021_013 (m11 PTB + lean generic + time guard) .769/.913/.041 | .501 | .563
s022_014 (m11 PTB + m7-legacy generic prompts + time guard) .767/.902/.041 | .569 | .517   <== FINAL
Mean(PTB, env_b, env_c): s010 .631, s022 .618, s021 .611, s015 .610, s014 .605, s019 .597. All within noise; s022_014 chosen on principle: best PTB route (m11), generic route identical to the m7 code that had the best env average, and the wall-clock time guard that protects long held-out transcripts (the 30-min per-trajectory limit; earlier versions have no guard).

## What worked
* Router with a generic prompt for non-PTB tasks (+.24 env_b, +.06 env_c over PTB-only prompt).
* Condensing + per-cluster verification with lineage (all later Writes of the same file are gold): precision from .32 (reference) to .65-.75, recall .83-.88.
* Voting 2-of-3 on PTB route and Bash pruning: +.03 LOC.
* Larger verify/condense clips and opencode-Edit pruning: PTB LOC .777/.746/.740 (mean .754).
## What did not work / null results
* Rules-digest checklist, extra generic classes, second-look scan, evidence-augmented verify, 50k chunks, top-k cluster truncation, n=3 on long transcripts: no gain on dev or on env scores.
* Generic verify off / lineage off: worse env_b (.497 / .477 vs ~.54).
## Noise
* PTB official LOC sd ~.03 for the voting pipeline; env_b sd ~.03; env_c sd ~.07. Dev (88 labelled rows) is optimistic on HIT (.98 vs official ~.88-.91).
## Diagnosis
* Gold is narrow (onset writes, specific file lineage); remaining loss is precision on long HealthBench/BFCL runs, codex-format runs (patch bodies hidden), and env-specific gold conventions unknown to us.
## Next
* Learn gold conventions for non-PTB environments (needs labels); calibrate cluster selection with a learned ranker on labelled rows; time-guard for 500k+ token transcripts (implemented in m14).
