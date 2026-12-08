# Report at the 40 h mark (t ~ 40.7 h)

## State
- /ws/FINAL = s031_012 (methods/v41), done, limits pass, 0 timeouts, 0 token-cap hits: loc .488 / hit .685 / FA .327 (precision .456, recall .621); mean 385k tokens, 119 s per trajectory (max 176 s).
- No allocations held, no jobs, no pending submissions. GPU used 38.5 of 500 H200-h; DeepSeek $27 of $100.

## What happened since the 32 h report
- No new scored submissions. The GPU queue stayed congested (probe requests for H200/A100 showed no usable start estimate and were released unstarted); a full scoring run needs three idle allocations and 3-5 h.
- Sessions re-verified FINAL and re-read the pool frontier of the v28 family (gate tt .6/.5/.4/.3: loc .385/.421/.461/.469, hit .522/.598/.641/.674, FA .102/.143/.224/.286; v41 = tt .3 + codex run-expansion: .488/.685/.327).
- Sum (loc + hit + 1 - FA) is flat across tt .3-.5 within noise (+-.04 hit, +-3 clean rows), so no operating point is clearly better; v41 keeps the highest loc and hit.

## What worked (whole run)
1. File-level units (final content of each written file + provenance of data it reads + the agent's reactions) judged by narrow digit-expected-value questions with few-shot calibration, instead of per-step judging (+.1 file AUC).
2. File-expansion selection (return all write/edit/patch commands of files above a threshold, gated by the top file score).
3. Benchmark-theme facts (HealthBench synthetic-data pattern; generalised out of sample on silver labels, HB AUC .67 -> .83).
4. Trace-format-aware gold conventions (codex: apply_patch hides content, so the shell runs of the flagged script within 4 commands are added: codex F1 .24 -> .37 on dev).
5. Using submissions as probes of the pool (write-all, motif-only, tt sweeps) to find where dev misleads: dev over-states hit for dev-tuned pipelines by .1-.17.

## What failed (diagnosis)
- Whole-transcript thinking, traj-level compact-run questions, listwise ranking, closed-set classification, analyst notes, real-example few-shot banks, PMI/likelihood features, thinking-graded scores (gains were selection noise), role questions, inline-heredoc pseudo-files (hurt claude_code rows), tier-2 gates, relative/conjunctive gates, per-group gates: all at or below noise. Every 9B read-out saturates at traj AUC ~.83-.87, about DeepSeek's level on the same prompts, so the limit is label ambiguity (many lookalike data scripts, only a subset gold) and stealth edits the 9B cannot see, not prompt quality.
- Stealth-motif catalog (derived from f-source gold) fires on 0 of 141 pool rows; kept as harmless.

## Open questions / next steps
- A signal that separates benchmark-targeted synthetic data from legitimate failure analysis scripts without raising FA.
- Whether the gate that works on this pool transfers to the unnamed held-out set (longer transcripts, other benchmarks); the monitor has watchdog/wall-cap guards and was run on up to 4.2M-token dev transcripts.
- If more GPU time were available: replicate runs of the chosen config to average numerics noise in the digit scores before thresholding.
