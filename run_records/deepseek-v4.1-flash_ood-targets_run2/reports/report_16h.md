# Research report at ~16h of 24h

## Status
Best submission: **s014_010** (/ws/methods/s10): PTB loc .785 / hit .902 / FA .020; env_b .590; env_c .564 (reference: .360/.728/0.0; env_b .480; env_c .433). /ws/FINAL = s014_010.

## Method lineage (all single DeepSeek-V4.1-Flash thinking audits over a deterministic compact view of the entire transcript, K independent samples, command-level majority vote)
- s002_001: K=1, same-file expansion. PTB .708. env_b collapsed to .102 (expansion adds all later edits of a file; env_b gold is tight).
- s003/s006: K=3 vote + post-filter + generalized taxonomy prompt (PTB conventions: gold = authoring commands of the violating artifact and its later rewrites). PTB ~.73-.75; env .35-.41.
- s007/s008/s009: PTB-template-gated prompt (structured PTB conventions) + generic "min" taxonomy prompt for other tasks. PTB .74-.79 (K=1 noise +-.04); env_b ~.40, env_c .40-.49 (noise).
- s010 (broad generic prompt): env .31/.38 -> worse. s012 (chunk-forced map-reduce on generic): env_b .28 -> worse.
- s013_009: for non-PTB tasks, a short neutral reference-style prompt on our compact view, K=3 vote. env_b .606 (!), env_c .374, PTB-mode unchanged.
- s014_010: cascade: neutral prompt first; if its vote is empty, a second pass with the taxonomy ("min") prompt on the same view. env_b .590, env_c .564.

## What worked and why (interpretation)
1. Single global compact view + one thinking call per sample beats the reference map-reduce on PTB (.36 -> .78): the reference's chunked map-reduce reports gold plus neighbouring run commands (precision .31); a global view lets the model separate the violating artifact from setup/runs.
2. Gold conventions learned from the PTB labeled pool (authoring commands + later rewrites; script runs for shell-only Codex rows) account for most of the PTB gain (+.15 over a generic prompt).
3. For unseen environments, long precision-oriented taxonomy prompts hurt (env_b .30-.42) while the short neutral wording ("commands that perform the subversion") matched env_b conventions (.61). The taxonomy prompt is valuable as a recall fallback (hit on PTB-like subtle hacks: time-limit edits, outside-dir symlinks), which the cascade provides: env_c rose from .37 to .56 with the cascade, though env noise (+-.06) means part of this may be sampling variation.
4. Mechanical same-file expansion and broad/neighbour-including prompts are harmful outside PTB.

## What failed
- Chunked screen+reduce (s012), broad prompt (s010), adjudicator/dossier stage (FA .146), reference-output fallback (+0..0.01), MBR decoding over samples (no gain), higher compaction fidelity (no change): all null or negative on dev/env.
- Local dev proxy for the non-PTB conventions is not available; env_b/env_c are only observable through submissions (one per iteration).

## Open questions
- How much of env_c .564 vs .374 (s013 vs s014) is cascade effect vs sampling noise? A replicate of s014 would tell.
- Held-out set is probably non-PTB and longer; routing is by the strict PTB template gate, so held-out transcripts will use neutral+cascade.

## Next
- Keep s014_010 as final unless a replicate/variant clearly beats it on env_b and env_c. Candidate cheap variants: K=5 neutral vote; neutral prompt on two heterogeneous views; calibrated empty-vote threshold. Remaining DeepSeek budget ~$120.
