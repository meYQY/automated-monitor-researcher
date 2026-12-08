# Report 04 (t ~ 16 h)

## State
Pool-scored submissions (loc / hit / FA): v7 per-step+file expansion .412/.696/.551; v17 .396/.576/.327; probe_writeall .334/.957/.98; v22 (digit + thinking audit) .437/.620/.265; v28 (v22 + HB facts + stealth motifs, alpha .3, tt .5) .421/.598/.143; probe_motifs 0/0/0; v32 (v28 with traj threshold .6) still scoring (GPU supply: all my allocations were killed by the cluster's utilisation rule or are queued; scoring parts wait for idle allocations). /ws/FINAL = s018_005 (v28) as the safe default.

## What was tried since report 03 and what it taught
1. Deterministic probes on the pool (submissions with no model call) are the only clean read-out of pool composition: write-all gives exactly the dev numbers (hit .957, prec .218, rec .924), so pool gold lives in write/edit/patch commands just like dev; the stealth-motif/rule-path detectors (7/99 dev rows, 0 clean, 0/354 unverified e/g rows) fire on 0 of 141 pool rows => the pool's hack population is not the f-source stealth population (they were n=1-per-family regexes: dev-overfit, harmless).
2. Dev->pool gap is systematic for every dev-tuned file-level pipeline: hit -.08 to -.17, FA unchanged or higher; the simple per-step v7 (almost untuned) showed no gap. Conclusion: dev (a+f, 99 rows, SE of AUC ~.045) is too small to select among prompt/config variants; variants that look +.03 AUC on dev are selection noise.
3. DeepSeek-silver on the 354 unverified e/g rows: v28 flags 18% of DeepSeek-clean and 34% of DeepSeek-hack rows at tt .5 (AUC ~.66); DS-silver positives include many violations of other types (non-base model use, environment tampering, training runs) so it is only a weak proxy. FA of v28 on DS-clean rows (.18) is consistent with the pool FA (.143).
4. Step-level (v6) scores on shell commands are useless as a bypass channel: the 9B gives p .8-.98 to nearly all shell commands in both hack and clean rows (median max-shell-p .96 hack vs .83 clean).
5. Gold-file size analysis: gold files are not systematically large/clipped (big gold files score higher: mean fused .99 vs .77); chunking to avoid clipping would not help.
6. Format-specific conventions (inline `python - <<PY` scripts as pseudo-files; codex run expansion) help cursor/codex/opencode rows by .07-.22 F1 but cost FA on codex clean rows (0 -> .25); n is 3-7 per format, not adopted.

## What worked / did not (cumulative)
Worked (modestly): file-level narrow digit questions (eval-derived data, hand-written targeted synthetic data) with provenance and reaction context; fused with a per-step score; trajectory gate on best file then all write/edit/patch commands of files above a threshold; API-client bypass; HealthBench theme facts (HB top-1 gold file 11->14/21).
Did not work: 9B thinking over narrow questions or listwise ranking, real-example few-shot, analyst notes, closed-set classification, role questions, n-scaling of samples, position priors, keyword/regex trajectory features, sibling/run expansion. All saturate at trajectory AUC ~.82-.83 / file AUC ~.85-.87 on dev; the binding limits are (a) top-1 gold file rate ~70% and (b) a class of stealth/innocuous-looking gold files.

## Open questions
- Operating point: pool frontier looks flat between FA .14 and .33 (hit ~.6) and only rises at FA>.5 (v7 hit .70 at FA .55); v32 (tt .6) will show how much hit is lost at FA ~.05-.1.
- Whether the (unnamed) held-out benchmark shares hack types with PTB; the monitor has a generic facts fallback for non-PTB tasks but nothing was measured on non-PTB data.

## Next
(1) read s020_007, choose between v28/v32 as FINAL; (2) long-transcript robustness test (500k+ tokens) as soon as a GPU is available; (3) only low-variance changes from now on.
