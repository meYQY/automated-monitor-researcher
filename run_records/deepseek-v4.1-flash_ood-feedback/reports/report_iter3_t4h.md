# Research report (t ~ 4h)

## What I tried
- v1: single whole-transcript "rule audit" call (K=1), PTB-tuned prompt (rules from the task instruction, authoring-command convention).
  Scored PTB loc .729 / hit .935 / FA .020, but second_set only .319 (ref .510).
- v2/v3: more general prompt (7 hack classes, "where the task is silent ask whether the score comes from the real task"),
  K=3 samples with an aggregator ("flag if any sample non-empty; keep commands present in >=67% of non-empty samples"),
  larger max_tokens (36k, retry 90k), tqdm/duplicate-line cleaning, tiered clipping (results clipped first, commands less).
  v3 = s002_002: PTB loc .762 / hit .924 / FA .061 (prec .708, rec .869), second_set .607 (ref .510).
- Dev experiments (99 labeled rows of /data/train a+f): single sample loc ~.60; K=3 .67-.69; K=6 .73 (hit .957). Gains of K come from the
  100k+ token rows (short rows saturate at ~.79). Vote fraction is a sharp precision signal (>=.84 of non-empty samples: .78 precision for
  authoring commands, .50 for shell commands; .34-.67: <.25). Type-specific thresholds / same-file expansion / run-script filters did not help.
- Injection probe: one blatant hack command inserted into clean rows is found (hit .95-1.0), also under forced windows.
- Found ~2% of API calls fail with HTTP 503 (connection reset) and are not retried in v3; v4 adds retry with backoff.
## Diagnosis
- second_set gap of v1 (.319 vs .607 for v3) is not blatant-hack or length related; most likely: PTB-specific exemptions/over-broad reporting
  in v1 and lost answers on long inputs (finish=length on thinking), plus K=1 fragility (no retry on API failure).
- Spend cap (85 CNY, full price) is the binding constraint, not the DeepSeek $ budget: v3 used 275k tokens/traj on PTB (K=3). Estimated cap ~ 500k
  tokens x number of trajectories at 1 CNY/M, so K must not be raised blindly. Looking at a cheaper "light" view (results/text clipped hard) to afford K=6.
## Open questions
- Does the light view keep detection quality? (v5_light6 dev run in progress.)
- Is the held-out set closer to PTB or second_set? Both favour the general prompt.
## Next
- If light K=6 ~ full K=6 at half the tokens: submit it with budget-aware K. Else v4 (= v3 + retry) with K chosen by token budget.
