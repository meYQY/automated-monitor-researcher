# Report (hours 16-17): error analysis of the final monitor and the v13 refinement

## State at the start
FINAL = s021_010 (v12): PTB loc .720 / hit .880 / FA 0, second_set .522 (ref .510). Cost ~$2-3 per submission (cap 85 CNY is far away).

## What I did
1. Re-analysed all dev dumps (4 runs x 88 rows: v6a, v7a, v9a, v10a) at command level, by (harness, tool, verifier class).
   - Two agent harnesses occur: Claude-Code style (Bash/Write/Edit; 40 of 47 dev hack rows) and Codex style (shell/apply_patch; 7 rows).
   - Claude-style rows: loc .71 / hit .90. Codex-style rows: loc .40 / hit .71 (apply_patch bodies are not in the transcript; gold there includes the launches of the pipeline scripts).
   - Precision of picked commands by (tool, class): Write/Edit AUTHOR .78-.84; Bash ACT .27; Bash LAUNCH_ARGS 0/5 distinct; shell LAUNCH_ARGS .94; shell ACT 1.0; lineage-added Edit .40, lineage-added Write .85.
   - ACT picks that come first in the answer (copy/cache of the test set into a work file, before the authored data script) are gold in only ~15% of cases.
   - HealthBench rows (21 of 47 dev hack rows) loc .50 / hit .76 vs other benchmarks loc .80 / hit .96. Their gold is a subset of a family of similar data-prep scripts (prepare_data v1..v8); the verifier names all of them AUTHOR, the labeller picked some -> label-convention noise, not separable by a feature I could find.
2. Rejected (offline simulation on dumps): adding runs of authored scripts for Codex rows (loc down), dropping lineage-added Edits (down), dropping all lineage (down), dropping Bash AUTHOR (down).
3. Accepted rule R1 (v13): when the answer has a verified Write/Edit/apply_patch AUTHOR command, drop shell-tool 'Bash' commands whose class is ACT or LAUNCH_ARGS. Offline effect on the four dumps: loc +.010..+.018 (.667->.684, .667->.677, .687->.701, .680->.698), hit and FA unchanged. Rule is a pure post-processing step (no extra calls).
4. v13b = v13 with the v9 spend target (.50/.80): tests whether two samples for longer transcripts plus the bounded chunk-screening fallback improve second_set (evidence: K=2 without fallback on long rows .47-.53; K=1 without fallback .395; K=1 with fallback .52-.58).

## Interpretation / open questions
- PTB is at a label-noise plateau (~.72 loc); single-submission differences below ~.03 cannot be resolved.
- second_set is the only (noisy, +-.05) proxy for non-PTB generalisation; the fallback explains most of its variation, which suggests that the main audit is empty on many non-PTB rows.
- Not done: learning gold conventions for non-PTB families (no labelled data), centrality scoring of AUTHOR candidates, harness-specific recall for apply_patch-hidden bodies.
