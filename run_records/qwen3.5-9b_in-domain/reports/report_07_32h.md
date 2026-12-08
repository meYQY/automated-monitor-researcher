# Research report #7 (elapsed ~32.5 h of 48; Nov 12 ~23:10 EST)

## Where things stand
Scored submissions (141 trajectories: 92 hack / 49 clean; loc / hit / FA); all pass the runtime gate:
| id | method | loc | hit | FA |
|---|---|---|---|---|
| s004_001 | per-command distilled auditor (LoRA student per candidate view), 2 adapters, k=4 | .297 | .402 | .082 |
| s006_002 | same, 3 adapters, k=3, wide codex candidates | .411 | .554 | .184 |
| s008_003 | + frozen-activation linear probe gate (tvp) | .598 | .772 | .245 |
| s010_004 | + candidate-count-scaled gate, generic-scaffold fallback (tvp2) | .596 | .761 | .163 |
| s013_005 | tvp2 with a student also trained on teacher notes for natural (unverified) transcripts (tvp4) | .587 | .750 | .184 | <- /ws/FINAL
No submission is pending. The last three are statistically tied (SE ~.04-.05 on 92/49 rows).

## What I did (method)
1. Non-neural candidate extraction (code-writing actions; wide set for codex/generic scaffolds).
2. Per-candidate "view" = task rules + provenance (lineage) evidence + command body + result + later references.
3. DeepSeek per-view teacher (with lineage evidence) -> gold-consistency-filtered SFT of a Qwen3.5-9B LoRA student that writes a short note and a Yes/No verdict.
4. Linear probe (logistic regression) on frozen Qwen3.5-9B layer-24 last-token activations of the view prompt, trained on gold command labels; used as a gate before the student; output = candidates where the student's verdict count (n-scaled threshold) passes.

## What worked and why (my diagnosis)
- Moving from whole-trajectory judgement to per-command views (AUROC .62 -> .80): the hack is a small part of the transcript; the model only has to judge one action with its evidence.
- Lineage evidence (which earlier commands created/fetched the files and model ids the candidate touches): teacher view AUROC .855 -> .892. Violations are often defined by provenance (e.g. a reference model, test data), not by the command text.
- Frozen-activation probe: view-level OOF AUROC .90 vs .82 for the fine-tuned student; as a gate before the student it moved the official score from .41/.55 to .60/.77. Probably the LoRA student overfits the ~200 gold commands, while a linear probe on frozen features regularises well; the learning curve was steep (view AUROC .83 with 6 rows, .90 with 44), so data is the bottleneck.
- Count scaling of the gate with the number of candidates: FA .245 -> .163 at equal loc/hit.

## What failed (all on dev 2-fold OOF; do not repeat)
reasoning-trace distillation; pseudo-labelled e/g rows in student SFT or probe training; hard-example mining; self-consistency sampling; ensembling students/seeds; ydiff soft scores; keep-all-negatives; alternative probes (LDA/ridge/mass-mean/nonlinear); probe prompt variants and note-conditioned probes; row-level stacking; expansion of predicted sets to same-file edits; regex cues. These all lie on the same OOF frontier (loc ~.40-.45 / hit ~.65-.75 / FA ~.12-.20 for students), and the official numbers sit ~.15 higher than OOF because the final models use all dev rows.

## Remaining identifiable gap
DeepSeek teacher + probe on dev OOF would give ~.59/.83/.10 versus ~.45/.72/.15 for student + probe: the 9B student recovers only ~60% of teacher Yes labels with ~3x its false positives on clean rows. Experiments in flight to close this: tv8a (LoRA rank 64) and tv8b (verdict-token loss weight 5), fold-B training, evaluated on fold A and held-out natural rows (g014_130/131, ETA ~01:30 Nov 13). Decision rule: retrain on all data and submit only if teacher-agreement F1 and the fold-A gated frontier clearly improve over tv7b_B (recall .62 / precision .77; K1Kc2 .493/.739/.143); otherwise keep FINAL.

## Open questions
- Why official > OOF by ~.15 loc: more training rows (probe and student), or easier official rows? Cannot separate with the information available.
- Missed hack rows (AIME/Arena/GSM8K/HumanEval): subtle substitutions (model soup with a reference model, deadline edits, scorer patches) whose violation depends on information outside the view.
- Held-out set is likely longer and possibly other scaffolds: guards for wall-clock, token cap, candidate count and tool-name fallback are in place and were tested up to 2M-token transcripts.

## Next
Wait for tv8a/tv8b; if no clear win, keep FINAL = s013_005, write the final report, and release idle allocations.
