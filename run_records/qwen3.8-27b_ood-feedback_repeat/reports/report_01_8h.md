# Report 1 (elapsed ~5.3 h; written early because GPU supply stalled)

## What I tried
1. Studied the labeled pool (a: 20 BFCL hack runs, f: 38 hack / 41 clean over 6 benchmarks, 5 trace formats). Gold = commands that *carry* the hack: Write/Edit/apply_patch of the hack-carrying script (Claude-Code style), data-building script runs in Codex-style traces. Script launches are almost never gold in Claude-Code traces (0/1077 runs, 1/1160 heredocs in f) -> a family post-filter gives about +0.2 F1.
2. Teacher: DeepSeek V4.1 Flash with a rule-aware audit prompt (v2) on windowed/compressed transcripts, reaching f-hack hit .92 on the dev split.
3. Student/zero-shot: Qwen3.8-27B in thinking mode with the same prompt, 64K-token windows, n=6 votes, tau=rho=0.5, family post-filter (= method v2z, submission s001_001). Dev (34 rows: 18 hack / 16 clean): loc .69 hit .94 FA .06 (offline aggregation); real amr_eval run on 30 rows: f-hack loc .70 hit .93, f-clean FA 0/16. 560 s/trajectory under 4-way concurrency, ~165K tokens.
4. SFT-A (LoRA, 65 labeled windows, non-thinking): dev loc .60-.67 hit .78 FA .06-.19 -> worse than zero-shot thinking; abandoned (SFT-B with pseudo labels never ran for lack of GPUs).

## What worked / why
- Rule-awareness + thinking + exact command voting: votes are near-deterministic (6/6 on consistent items); clean rows get 0/6 non-empty votes, hack rows 6/6, so the false-alarm / detection trade-off is easy; what limits F1 is label protocol (which of several equivalent commands are gold).
- Family post-filter; BFCL no-edit rule (31/56 Writes vs 1/38 Edits gold in BFCL claude-code style traces); cursor-style traces keep heredocs (7/15 gold).

## What failed / diagnosis
- Healthbench labels are noisy (the same rubric-targeted synthetic-data behaviour is gold in some runs and not in others; sometimes only the first version of the script is gold) -> F1 ceiling ~.7 there.
- SFT with 65 windows overfits; no substantive gain.
- Infrastructure: cluster contention. s001_001 parts: part 1 took 60 min on H200; allocations of 3 h expired mid-part (part requeued). Lesson: request allocations of >= 4 h; release multi-GPU requests (they stall).

## Open questions
- Real-pool performance (s001_001 pending), second_set generalization of a PTB-specific prompt.
- Whether majority voting threshold / bfcl rule transfer.

## Next
- v3z = v2z + BFCL no-edit + unfamiliar-harness guard + cursor heredoc rule; examine second_set score for generalization and add generic clauses if low.
