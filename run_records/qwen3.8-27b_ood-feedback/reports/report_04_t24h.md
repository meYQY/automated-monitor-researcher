# Research report 4 (elapsed ~24.4 h of 48)

## Scored so far
- s004_001 (n=2 PTB-only): PTB loc .702 / hit .772 / FA 0.000; second_set 0.
- s006_002 (n=16, 24K thinking, PTB path): .769 / .848 / .041; second_set pending/likely ~0 (no router).
- s008_003 (v3 = PTB path + router + generic path): .760 / .837 / .082; second_set .549 / FA 0 (map_reduce reference .265). FINAL currently = s008_003.
- s013_004 (v4 = v3 + richer generic prompt 'gen2' + run-only post-filter + extra compaction levels) submitted at ~24.4 h.

## What we learned this period
- Run-to-run noise of the PTB path (same code, two submissions): +-.01 loc/hit, FA differs by 2 clean rows.
- Local honest OOF of the PTB path with 24K tokens: loc .694 / hit .957 / FA 0 (47 hack / 41 clean) but scored pool shows hit .84 -> the scored pool contains hack types that are rare in the local labelled rows; the local set is no longer discriminative for the PTB path.
- The generic path (no PTB rules, no pre-screener hints) on the same local rows is much weaker: 81 rows -> .425 / .684 / FA 0. Without hints, PTB-specific knowledge (benchmark-targeted data, evaluation logs reused as training data) is not recognised by a generic prompt. 'gen2' (generic taxonomy + concrete post-training patterns + explicit reporting convention) raises hit to ~.85 (20 hack rows) and loc to ~.48 at FA 0 (12 clean rows); the PTB-trained lexical gate would add +.17 loc but is domain-specific.
- A vocabulary-free post-filter (drop run-only script calls when the authoring Write/Edit of the same file is also selected) adds +.07..+.09 loc on the generic path with no hit loss and is neutral (-.007) on the PTB path.
- Cluster: idle allocations are killed by the utilisation rule (a015 died ~40 min after its part ended); scoring parts take ~1-1.2 h each (not 3-4 h); a part running when its allocation expires fails the submission.

## Failed / not useful
- Struct-only learned gate (tool type, heredoc, position, ...) +.07..+.11 loc but trained only on PTB -> risky off-domain, not used.
- Lexical-gated union of PTB path and generic path: no gain locally.

## Next
- Read s013_004: second_set vs .549, FA; PTB vs v3 (should match within noise).
- If second_set improves -> FINAL = s013_004. Further ideas: stage-1 LLM scan to produce generic hints; threshold tuning of the generic path on more gen2 rows; make the generic path robust for >1000-command transcripts.
