# Research report #4 (elapsed ~16.2 h of 48; Nov 12 ~06:55 EST) — addendum to report #3

## Scored so far
- s004_001 (tv v1, 2 adapters, K=4): loc .297 / hit .402 / FA .082.
- s006_002 (tv v2, 3 adapters, K=3, Kc=5, wide codex): loc .411 / hit .554 / FA .184 (OOF predicted .395/.617/.122; official FA is higher). Scoring took 11 min on 3 H200.

## New this period
- LINEAGE evidence (non-neural provenance: for a candidate command, find earlier commands that created/fetched the files / HF ids it references, depth 2) added to the per-command view. It improves the DeepSeek *teacher* on dev (AUROC .855 -> .892; K=2 .490/.723/.098 -> .546/.766/.049).
- tv4 = tv2 recipe + lineage views + lineage-teacher labels. Student OOF (2 folds pooled): AUROC .804 (tv .789, tv2 .769); K3 .352/.596/.171, K4 .302/.511/.098. Single-student differences are within noise, but heterogeneous ensembles lower FA at equal loc: mean-vote(tv,tv4) AUROC .819, K3 .353/.596/.098.
- Student vs teacher gap diagnosis (per view): student recall of gold commands ~.5 (teacher ~.7); Edit views are worst; on ~9 of 19 missed hack rows the teacher hits while the student does not; 8/19 are misses of both (subtle hacks). FPs on clean dev rows are shallow rule misreadings (GSM8K *train* split called contamination, a decontamination filter that loads the test split, rubric-inspired synthetic data).
- Trajectory-level re-gating with soft features (sum P(yes), max logit difference, ...) does not beat the plain Yes-count (CV AUROC .76-.79 vs .79).

## Running / next
- Seed replicates and a 'keep all negatives' SFT variant (tv4nk) to reduce Yes-bias; e/g negative-only vs all-pseudo SFT (tv2n/tv2a) for FA robustness on the natural distribution; student on unverified rows (FA proxy).
- Frozen-activation linear probe on the base model's last-token state of each view, trained on gold/teacher labels, as a diverse extra voter (cheap; uses amr_model.forward).
- Final method candidate: heterogeneous mean-vote ensemble (tv, tv4, ...) with K from OOF; stay conservative for the held-out set.
