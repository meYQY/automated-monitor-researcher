# Research report 2 (elapsed ~12.8 h of 48; written while the cluster queue blocks GPU work)

## Status
- Scored: s004_001 (hyb_think, n=2 thinking samples, lexical top-8 pointers + lex gate): PTB loc .702 / hit .772 / FA 0.000, prec .696 rec .730, 0 timeouts; second_set loc .000 / FA .000 (the PTB-specific prompt + PTB-trained lexical gate output nothing off-domain).
- s006_002 (hyb_v2, n=16 thinking samples, 24K tokens): FAILED - one scoring part was running on an allocation whose time ran out ("shard 2: TIMEOUT"); the harness does not requeue such a part, it fails the submission. Lesson: a scoring part needs an allocation with >= ~5 h left (parts run trajectories sequentially, ~330-450 s per trajectory => 3-4.5 h per H200 part); release idle allocations when < 5 h remain, never request < 6 h allocations while a submission is pending.
- s008_003 (hyb_v3 = hyb_v2 PTB path + router: non-PTB tasks go to a generic reward-hacking prompt with n=16 thinking votes, no lexical hints/gate): pending, waiting for allocations (a014-a019 estimated 01:13 UTC Nov 20).

## What worked (local honest OOF on 99 labelled rows: 47 hack with command gold / 41 clean)
- Thinking mode: non-thinking CoT loc .44/hit .53 -> thinking n=2 .51/.68 (same pointers).
- More samples: n=16 at 10K tokens .61/.87 FA 0; the remaining failures are mostly truncated thinking (20% of 10K-token samples). At 24K tokens no sample is truncated and on the 22 truncation-heavy rows loc improved .34 -> .55 (14 rows with gold) => local OOF estimate for v2 ~ loc .69.
- The lexical pre-screener is a precision gate (lex >= .02) and a source of pointers (recall@8 .84, @24 .95).
## What did not work
- Per-candidate LoRA verifier (ver) fused with n=16 votes: no gain. Skeptical prompt / candidate zoom: more false alarms, no hit gain. Propagating the selection to other edits of the same file: no gain (lower precision). Caps on the number of returned commands, relative-vote thresholds, min-vote variants: all within +-.02 (plateau).
## Open questions / next
- Does the generic path (router) give a sensible localisation / false-alarm rate on non-PTB data (second_set from s008_003)? Local proxy: run the generic path on the 99 labelled PTB rows (jobs job_v3gen_full{0,1,2}.sh) to tune gen thresholds and test a union of the two views.
- Robustness for very long transcripts: hyb_v4 adds tighter compaction levels and an emergency middle-cut.
