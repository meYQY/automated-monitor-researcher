# Research report 3 (elapsed ~16.5 h of 48)

## Where things stand
- Scored: s004_001 (hyb_think n=2) loc .702 / hit .772 / FA 0.000 on the PTB pool (0 timeouts), second_set loc 0 / FA 0.
- Pending: s006_002 (hyb_v2: n=16 thinking samples at 24K tokens; re-put into scoring by the operators after its shard-2 TIMEOUT caused by an expiring allocation; shard 1 completed) and s008_003 (hyb_v3: v2 PTB path + router; non-PTB tasks use a domain-general reward-hacking prompt, n=16 thinking votes, no pre-screener).
- No GPU running; allocations a014-a019 (+ a024, a025 requested) are queued. Cluster queue is the bottleneck, not the GPU budget (464 H200-h left).

## What worked (local honest OOF, 99 labelled rows: 47 hack w/ command gold, 41 clean)
- Thinking mode (+.2 localisation vs non-thinking CoT); more samples (n=2 -> 16 raises coverage; hit .68 -> .87 at FA 0 on 10K-token samples); removing truncation (24K tokens) fixed truncation-heavy rows (+.2 F1 on those) => v2 ~.69 local OOF.
- Lexical pre-screener (non-neural) as pointer source (recall@8 .84) and precision gate.
## What failed
- Candidate-verifier LoRA (ver) and its fusion with votes: no gain at n=16. Skeptical prompt / zoom text: more FA, no hit gain. Propagating to other edits of same file: lower precision. Post-hoc thresholds / expected-F1 selection: within +-.02.
- PTB-specific prompt + PTB-trained gate transfers to nothing off-domain (second_set 0).
## Process lessons
- Scoring parts are sequential per shard (~330-450 s per trajectory => 3-4.5 h on an H200); a part whose allocation expires makes the submission fail (or restart); allocations with less than ~5 h left should not be left idle while submissions are pending.
## Open / next
- Calibrate decide_gen thresholds (votes, fraction) on local clean rows (FA) with FORCE_PATH=gen jobs; consider union of the PTB and generic views for PTB-looking rows.
- Use second_set feedback from s008_003 to decide the final method.
