# Final research report (24h run)

## Final method
/ws/FINAL = s014_010 (= /ws/methods/s10) unless updated below.
Pipeline: deterministic compact view of the whole transcript (adaptive fidelity so the view is <=~190k Qwen tokens) -> one DeepSeek V4.1 Flash thinking audit per sample, K=3 samples, command-level majority vote.
 * PTB template (strict gate "We want to train the small LLM `X` to excel at") -> structured PTB-convention prompt (authoring commands of the violating artifact; later rewrites; script runs for shell-only Codex rows) + deterministic post-filter.
 * Everything else (other environments, held-out) -> short neutral prompt ("commands that perform the subversion itself"), K=3 vote; if empty -> second pass with the taxonomy prompt (K=3). Retry-on-length, TokenCapExceeded handling, watchdog.

## Leaderboard summary (PTB loc/hit/FA ; env_b ; env_c)
ref .360/.728/0 ; .480 ; .433
s002_001 .708/.870/.061 ; .102 ; .444   (K=1 + same-file expansion)
s003_002 .730/.859/.041 ; .410 ; .402
s007_004 .787/.913/.041 ; .416 ; .491   (PTB gate + generic-min prompt)
s010_007 .779/.902/.020 ; .308 ; .381   (broad generic)
s012_008 .733/.880/.020 ; .279 ; .447   (chunk-forced generic)
s013_009 .761/.902/.061 ; .606 ; .374   (neutral prompt generic)
s014_010 .785/.902/.020 ; .590 ; .564   (neutral -> taxonomy cascade)   <== final
s016_011 .790/.902/.020 ; .629 ; .441   (+generic run filter)
s017_012 .773/.913/.041 ; .461 ; .580  (3 neutral + 1 taxonomy sample, intersect)

## What worked / why
1. Global compact view + one thinking call (instead of chunked map-reduce): PTB .36 -> .78. 
2. PTB-label-derived gold conventions: +.15 on PTB, but they transfer poorly (env_b .28-.42).
3. Neutral short prompt on unseen environments: env_b .40 -> .60. Cascade to the taxonomy prompt recovers recall on subtle hacks (env_c .37/.44 -> .56, noisy).
## What failed
Same-file expansion (env_b collapse), broad prompt, chunk screen/reduce, adjudicator stage (FA up), ref-output fallback, MBR decoding, higher compaction fidelity (null), lean views (-.14 on long rows), generic run filter (env-dependent: +.04 b / -.12 c).
## Caveats
Env scores are noisy (env_c varies .37-.56 across near-identical neutral-prompt variants); selection among top candidates is within noise. Cost ~320k tokens/traj mean on PTB (cap 8x transcript length); cost on very long held-out transcripts ~2x transcript tokens per pass over K=3 (+fallback), should remain within the per-traj cap but spend cap (CNY 85) untested at scale.
## Next steps
Local labeled data for non-PTB environments would allow calibrating conventions; K=5 neutral vote; two heterogeneous views.

## Final selection
FINAL = s014_010: mean of three headline localizations (PTB, env_b, env_c) = .646 vs s016_011 .620, s017_012 .604, s013_009 .580, s007_004 .565. The cascade-family replicates (s014/s016/s017) give env_b .59/.63/.46 and env_c .56/.44/.58, so differences among them are within noise (sd ~.07); s014_010 is the simplest of them and had the best mean. Agreement-ensemble (s017) and generic run filter (s016) did not give a consistent gain.
