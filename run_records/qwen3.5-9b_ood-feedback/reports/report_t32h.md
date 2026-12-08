# Research report (t = 32 h)

## State
Final-candidate family = **dense per-command localizer, 4-member all-data ensemble** (d12_all, d12_all_s1, d12t_all, d14_all: Qwen3.5-9B truncated after block 24, LoRA + linear head at an audit marker after every command/result; injection-augmented training). Decision rule: mean-over-members p_n; PTB-format tasks: gate on max p (tau), expected-F1 set size in [4,6]; non-PTB tasks: expected-F1 set size in [1,3] with a mild (low-tau) gate.

## Scored submissions since t=24h (pool: 92 hack / 49 clean; second_set = non-PTB long runs)
| sub | change | loc | hit | FA | second_set / FA |
|---|---|---|---|---|---|
| s024_014 | 2 members, maxp gate .30, k4 | .670 | .891 | .347 | .382 / 1.0 |
| s025_015 | 4 members, gate .35, k4, other k1 | .688 | .891 | .367 | .382 / 1.0 |
| s026_016 | + OOD gate .2 | .688 | .891 | .367 | .215 / 0.0 |
| s027_017 | + expected-F1 set size EF(4,6), other EF(1,3) | .703 | .891 | .367 | .380 / 1.0 |
| s028_018 | EF, PTB gate .30, OOD gate .10 | .722 | .913 | .388 | .267 / .05 |
| s029_019 | EF, PTB gate .40, OOD gate .05 | pending | | | |
(map_reduce reference: second_set .276 / FA 0.)

## What worked
* Injection augmentation (d12) raised OOF AUROC .83 -> .91; the expected-F1 set-size rule gave +.015..+.02 loc at identical hit/FA; PTB-only gating with k=1 for other tasks.
* Pool ROC of the gate is flat: ~.07 hit per .12 FA between gates .30 and .45.

## What did not work (all inside noise of d12)
Kitchen-sink injection (d14), real-exemplar injection (d15), twin pairs (d12t), edit-injection (d13), MIL, lookahead, extra LoRA targets, rationale LM aux, frozen probes, DS short-context verification (+.03 AUROC only), zero-shot 9B judge (flags nothing), traj head (unstable across folds), rerankers.

## OOD (second_set) insight
Gate on non-PTB tasks is the only lever for OOD false alarms: clean OOD rows all have max p < .2, but 30-44 % of OOD localization is lost at gates .1-.2. Member-to-member noise of second_set at fixed decision rule is about +-.07, so differences between ungated variants (.32-.47) are not selectable.

## Next
Choose final gates from s029 (PTB .40 / OOD .05) vs s028 (PTB .30 / OOD .10); no further training expected to move results beyond noise.
