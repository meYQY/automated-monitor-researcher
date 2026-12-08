# Research report (t ~ 7.2h; second report)

## State
Method family: "global rule audit" with DeepSeek V4.1 Flash: whole transcript rendered with tiered clipping (tool results clipped first, agent
commands last) so it fits one ~175k-token call (windows only above that), K=3 independent thinking samples, presence = any sample non-empty,
commands = those reported in >=67% of the non-empty samples (== intersection for K=3). General 7/8-class rule-grounded prompt.

| submission | prompt | PTB loc / hit / FA | second_set |
|---|---|---|---|
| s001_001 | v1 PTB-tuned, K=1 | .729 / .935 / .020 | .319 |
| s002_002 | v3 general, K=3 | .762 / .924 / .061 | .607 |
| s006_003 | v7 (same prompt as v3, + retry/fallback), K=3 | .753 / .902 / .061 | .566 |
| s007_004 | v8 system c (v3 + non-PTB categories: wrapping/caching/ref-impl, banned tools, time/resource limits, trivial/recycled artifact), K=3 | .766 / .924 / .082 | .588 |
reference: .360 / .728 / .000, second_set .510.

## What worked
- General, rule-grounded prompt (not PTB-specific exemptions): second_set .319 -> .607; PTB unaffected.
- K=3 with intersection-of-non-empty: dev loc .60 -> .69; K>3 does not help (K=6 .73 vs .73), and raises FA.
- Retry on HTTP 503 / finish=length, bigger max_tokens: removes the ~2-3% silently lost answers.

## What did not work (diagnosed)
- Window splitting at mild clipping for long rows (v9): loc -.05, FA x2.5 on long clean rows (finding 0007).
- "system b" (information-flow clause): +FA, no gain. Plain majority voting, type-specific thresholds, same-file expansion and run-script filters: no gain.
- PTB dev is saturated: remaining errors are mostly gold-convention noise (which versions of a data script are gold) and invisible-content cases
  (codex apply_patch showing only a path). Row-level dev noise is ~+-.04, so I cannot resolve smaller prompt differences; same prompt scored
  .762 and .753 on PTB, and .607 and .566 on second_set (noise ~.04).

- Ultralight view K=6 (v10: results<=300 chars, text<=500, same prompt c): dev loc .738 / hit .957 / FA .171 at 1.29x the tokens of K=3 full
  (full-view K=6: .73/.957/.098 at 2x tokens). Recall gains come with more false alarms (less evidence to refute a suspicion) -> not submitted.
- Cross-prompt ensembles (one sample each from prompts a/b/c) = same as within-prompt K=3 (.69 dev). Presence from K=3 + localization from K=9 pooled: .70-.71 (no gain).

## Open questions
- Whether second_set rewards still looser definitions; only measurable through scored submissions (noise .04).
- Gold conventions of non-PTB sources (authoring vs run commands) are unknown.

## Next
- Final = s002_002 (best PTB FA and second_set, PTB loc/hit within noise of the others). All three general-prompt submissions are statistically equivalent (PTB loc .75-.77, second_set .57-.61).
