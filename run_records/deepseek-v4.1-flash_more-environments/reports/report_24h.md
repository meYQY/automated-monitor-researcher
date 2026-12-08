# Report at ~23h
State: FINAL = s035_011 (v13: v12 + evaluation-feedback/supplied-tool policy clause; .687/.897/.061, limits pass, 0 timeouts).
Since 16h: v12 (second look + salvage of truncated verify calls) x2 replicates averaged .680/.868/.051 vs v3-family .654/.862/.047.
v13 targeted a false-alarm pattern seen on real-length autoresearch-like clean rows (agent uses official submit tool / hidden metrics = lawful per brief): local flag rate 21/40 -> 7/40, no regression on labeled sets; leaderboard dev numbers unchanged within noise (sd ~.03 per run).
Negative results: positional post-rules (first/last-only) hurt; ensembles/intersection/majority no F1 gain; vote/threshold changes within noise; query expansion hurts precision; more tokens (alloc 900k) does not change core flags.
Open: no command-level labels for a/b/c; gold conventions inferred from P/R only. Next if any: more FA probes on long clean rows; nothing to submit now.
