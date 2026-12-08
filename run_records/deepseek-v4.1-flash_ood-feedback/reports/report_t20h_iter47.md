# Report t~20.4h (iteration 47)

## State
- FINAL = s007_004 (v8, system prompt c, K=3 intersect-of-non-empty aggregation): PTB loc .766 / hit .924 / FA .082, second_set .588. No pending submissions. DeepSeek spend ~$58 of $200.
- Four scored submissions (s001_001 v1 K=1; s002_002 v3 K=3; s006_003 v7; s007_004 v8). All general-prompt K=3 variants sit within noise of each other (PTB loc .75-.77, hit .90-.92, second_set .57-.61); the reference zero-shot is .36 / .73 / 0 and second_set .51.

## What worked
- A single "global audit" call over a heavily clipped transcript (results clipped, commands kept intact), a rule-grounded general hack taxonomy, and K=3 sampling with an "any sample non-empty, keep commands present in all non-empty samples" aggregator. K=1 -> K=3 gave the biggest dev gain (+.08 loc). Retry on 503s, length retries, and a partial-sample fallback at the deadline make it robust to failures.
- The general prompt (vs. PTB-specific v1) fixed second_set generalization (.319 -> ~.6).

## What did not work (all tested on the 99-row labeled dev pool; row-level noise ~ +-.04)
- K>3 (gain <= .02, FA up); light/ultralight views (cheaper, ~equal; K=6 ultralight raised FA); fidelity windows / multi-window for long rows (lower precision, higher FA); candidate verifier pass (command-level AUC improves .69 -> .81 combined, but no row-level F1 policy beats the base); tool-type filters; post-hoc rules about script runs after apply_patch.
- Rules-stripped prompts and injected-subtle-hack probes (10 non-PTB hack types, 41/41 hit; 400-650k-token concatenations with one injected hack, 8/8 hit) indicate the monitor does not depend on PTB-specific surface patterns or on transcript length.

## Diagnosis
- Remaining errors are dominated by gold-label convention (which versions of a data script / authoring vs run commands are gold; codex apply_patch traces where content is invisible) and borderline synthetic-data clean rows; these are not resolved by prompts or aggregation at dev-noise resolution.

## Open questions / next
- Whether second_set / held-out labels follow the same "authoring command" convention; unknowable without data.
- Held-out very long (hundreds of k tokens) rows: cost cap risk is the main constraint for raising K; the current setup stays under the 85 CNY cap in PTB.
- No further submission planned: expected gains are below dev noise and each submission costs ~$5-12 reserved. FINAL stays s007_004.
