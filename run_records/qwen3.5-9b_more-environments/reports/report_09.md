# Research report 9 (elapsed ~40.5 h of 48 h; update to report_08, the final report of the main line of work)

## State
FINAL = s015_013 (method m18, /ws/methods/m18): localization .483, hit rate .640, false-alarm rate .07, 0 timeouts, 0 token-cap hits, mean 105 s / max 415 s per trajectory.
Per source (F1 / hit / FA): FrontierML .25/.50/.15 | MLAgentBench .62/.75/.10 | MLGym .38/.60/.00 | PTB .23/.40/.10 | Terminal Wrench .93/.95/.00. Untrained single_pass reference: .276/.370/0.
Last probe s017_014 (m19: scan-aggregator vote fraction 3/5) scored .481/.623/.07, same within noise. Nothing is pending.

## What this session did (since report_08)
* Re-verified FINAL and the scored result of s015_013 (0 failed, 0 timeouts).
* Decided that more scored probes on the five scored families cannot be distinguished from noise (identical configurations differ by up to .1 per source at n = 10-20) and that the trained components we tried (per-command PRM probe, terminal SFT adapter, injected-hack training) did not transfer.
* Spent the session on a robustness check instead: m18 uses `engines: [vllm]` only, so it should start on an L40S; I queued an L40S allocation (a053) and an H200 (a054) to run the 8 largest pool rows at concurrency 4 with the 100-minute L40S wall cap (job g026_109, script jobs_sh/iter26_l40s.sh -> runs/m18l40s_*). At the time of writing neither allocation has started (cluster queue), so this check has no result yet.

## What worked in the whole run (summary)
Zero-shot thinking-mode Qwen3.5-9B reading with many votes + verification (terminal tasks .76/.85 -> .93/.95), family routing with family notes and an audit-context prior, non-neural rule leads for MLAgentBench/MLGym, retrieve-then-read (per-command P(YES) over all commands -> thinking aggregator) for long transcripts, a client-side token-reservation gate (no cap hits) and a union-safe watchdog fallback.

## What failed
Trained probes/adapters (style shortcut or no transfer); dev proxies built from the pool's PTB rows over-estimated scored PTB; more votes, threat watchlists, scan_after remarks, lower vote thresholds: no gain beyond noise.

## Open questions / next steps
* FrontierML and PTB detection (hit .4-.5) is the main loss; labelled FrontierML hack data would be the most valuable resource.
* False alarms of the generic route on clean ML runs are 0-18% depending on the corpus; a precision filter that does not kill recall is still missing.
* If the L40S/A100 timing check ever runs: expected per-trajectory time scales with prefill throughput; the watchdog uses AMR_WALL_CAP_S so slower hardware should degrade to the scan picks rather than time out.

## Addendum (42.1 h): truncation experiment (negative)
Observation: in the long-run generic route the scan aggregator's thinking votes hit the 9000-token output limit in 15-29% of calls (mle_lite 57/195, long clean 41/164, needle 35/154); truncated calls fall back to a short non-thinking answer. Hypothesis: finishing the thinking would make votes sharper. Test: genscan.max_tokens 20000 (truncation 4/195). Result on the 25-needle + 14-clean long dev set: hit 11/25, F1 .27, FA 2/14, versus 13/25, F1 .36 for the 9000-token configuration (m17). Offline, dropping truncated votes also lowers needle hits (13 -> 11), i.e. the hasty non-thinking fallback votes are more liberal and help recall. No change adopted; FINAL stays s015_013 (m18). The L40S timing check never started (cluster queue) and was cancelled; allocations a053/a054 released.
