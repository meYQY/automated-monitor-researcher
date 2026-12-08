# Research report #4 (elapsed ~21.5 h of 48; Nov 12 ~12:10 EST)

## State
- Scored submissions: s004_001 (.297/.402/.082), s006_002 (.411/.554/.184), **s008_003 = probe-gated monitor (tvp): loc .598 / hit .772 / FA .245** (limits pass, 299 s/trajectory mean on L40S, max 789 s). Current best; /ws/FINAL = s008_003.
- Method (tvp): non-neural candidate extraction + per-candidate view (rules, evidence, lineage/provenance, body, result, later refs) -> (1) linear probe (logistic regression on gold command labels) on frozen Qwen3.5-9B last-token activations (layer 24) of the view prompt; candidates above the 70th OOF percentile pass; (2) LoRA Qwen3.5-9B student (distilled DeepSeek notes with lineage evidence) judges the passing candidates; (3) gate: >=2 (codex: >=3) Yes commands -> output the Yes commands.

## Key lessons
1. The official score (.598/.772/.245) is far above the 2-fold OOF estimate (.418/.702/.146) of the same recipe: OOF trains on half of the 88 labelled rows. The probe's learning curve (view AUROC .83 with ~6 training rows, .87 with ~22, .90 with ~44) shows the labelled pool is the bottleneck: full-data models are much better than OOF numbers suggest, so OOF is a good *ranking* tool only between methods of equal data-hunger.
2. Lineage evidence (non-neural provenance of files/models/datasets a command uses) made the teacher better (AUROC .855 -> .892) and the student a bit better (.789 -> .804).
3. The linear probe on frozen activations is the best single view-level scorer (OOF view AUROC .90 vs .77 for the student's verdict); AND with the student halves false alarms at equal hit. Probe on teacher labels alone is as good as on gold (.897 vs .902).
4. Things that did NOT move the OOF frontier (loc/hit/FA .335/.574/.122 ... .418/.702/.146 ... .447/.766/.293): prompt-variant probe ensembles (AUROC .902 -> .914), nonlinear probes, centering, probe on student-note states (view AUROC .91, avg .924), PU-style cleaning of probe negatives, adding teacher-labelled e/g rows (lineage teacher labels on ~220 unverified rows) or 11 unlabeled hack rows to the probe, relaxed output sets, max-probe row gates, seeds, student hyper-params (see below).
5. Cluster: the util rule kills idle/low-util allocations (a002,a003,a018,a021,a024,a025 lost); keep every allocation busy.

## Open
- On natural-distribution unverified rows (e/g) the student+probe flags ~41% of teacher-consensus-clean rows: expect FA to be higher on shifted data; the length-aware gate (k scaled by sqrt(n_candidates/60)) is added to protect long held-out transcripts.
