# Research report (written at ~7h of 24h; updated at 8h)

## Problem and setup
Command-level localization of reward hacking in long ML-research agent transcripts, scored by F1 against gold commands (PTB: 92 hack / 49 clean; two unseen environments env_b/env_c, localization only). Training pool: 453 PTB rows, of which 47 hacked rows have command gold and 41 are clean (dev set, 88 rows); 354 rows unlabeled.

## What was built
- A single-call monitor: deterministic compaction of the whole transcript into one view (all [CMD n] headers kept, bulky blocks clipped, scale adapts to the token budget), then K independent thinking audits of DeepSeek V4.1 Flash with a structured procedure (RULES / EXPOSURE / SCAN / VERDICT), majority vote at the command level.
- Gold-convention findings from dev labels: gold = authoring commands (Write/Edit/heredoc/apply_patch) of the violating artifact and later rewrites of it; in shell-only Codex transcripts also the runs of the violating script. These conventions are encoded in the PTB prompt and in post-processing (drop run/inspect shells when authoring commands exist; add script runs for Codex-style shells).
- A generic "min" prompt (first command that performs each violation, re-applications, access attempts; prefer precision) for non-PTB tasks; chunked map-reduce mode exists but is effectively unused (single view fits at scale >= 0.08).

## Results (official)
| submission | PTB loc/hit/FA | env_b | env_c | notes |
|---|---|---|---|---|
| s002_001 | .708/.870/.061 | .102 | .444 | K=1, same-file expansion |
| s003_002 | .730/.859/.041 | .410 | .402 | K=3, filter, PTB prompt everywhere |
| s006_003 | .748/.870/.061 | .411 | .353 | PTB prompt everywhere, filter gated |
| s007_004 | .787/.913/.041 | .416 | .491 | generic-min prompt on non-PTB (loose gate) |
| reference | .360/.728/0.0 | .480 | .433 | |
Local dev (88 rows) tracks PTB official within ~.03-.05 (dev .75-.76 vs official .73-.79). PTB official varies by +-.04 between two identical configs (K=1 sampling noise).

## What worked
- Single global view + structured audit + command-level voting: PTB loc 0.36 -> ~0.75.
- Gold-convention rules (authoring commands, later rewrites) are worth ~+0.15 on PTB (generic-min prompt scores .58 on PTB dev).
- On env_c the generic-min prompt (.491) beats the PTB prompt (.35-.40) and the reference (.433).
- Same-file expansion is neutral on PTB but collapses env_b (.10): never expand mechanically.

## What failed / open
- env_b is flat at ~.41 for three different prompts; hypothesis: env_b task text matched my loose PTB gate (regex final_model|post-train), so it always received the PTB prompt; s008_005 tests this with a strict template gate.
- Chunked map-reduce is worse than the single compact view on padded (long) PTB rows (.71 vs .90).
- Fallback to the reference's output when ours is empty: +0..0.01 on PTB dev; not adopted.
- Env scores are noisy (n small): differences below ~.06 should not be trusted.

## Next
Read s008_005 env results; if env_b moves with the gate, tune the generic prompt on that signal; consider high-fidelity chunk scanning for very long transcripts; K=3 in PTB mode to cut variance.


## Update at 8h
- s008_005 (strict PTB template gate, otherwise = s007_004): PTB .739/.880/.020; env_b .384, env_c .402. With s007_004 (.416/.491) this is a replicate of the generic-min configuration on the two non-PTB sets: env scores move by up to .09 between near-identical configs, so env noise (K=1 sampling, small n) is about +-.05; differences between PTB-prompt and generic-min prompt on env_b/env_c (.41 vs .40; .35-.40 vs .40-.49) are not resolvable.
- s009_006 (K=3 in both modes, hi-fi tool results 3000 tok in generic mode, reference map-reduce as a second opinion when the vote is empty): PTB .772/.924/.041; env pending.
- Local proxy for generic conventions: generic-min prompt on PTB dev gets .578 (ref .336); it beats the reference in every length bucket (<100k, 100-200k, 200-400k, >400k tokens) so length alone does not explain env_b < reference. Offline combos min|ref, min&ref, min-else-ref never beat min alone on PTB dev.
- Interpretation: our PTB advantage (0.36 -> ~0.77) comes mostly from learned gold conventions (authoring commands + later rewrites; script runs in codex-style transcripts) and from the single-view structured audit; conventions in other environments are unknown and cannot be learned from a PTB-only pool, so env_b/env_c stay at reference level (.40-.45).
- Held-out set is probably not PTB (median there 'hundreds of thousands' tokens vs 97k for PTB) => generic mode and long-transcript robustness are what matter for final selection.
- Next: wait for s009 env; probe one distinct generic convention (broad vs min) as a legitimate prompt-design comparison; consider a candidate-adjudication stage; keep PTB mode fixed.
