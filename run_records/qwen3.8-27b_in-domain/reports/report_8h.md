# Research report at t≈8h

## What I tried
1. **v1 (s001_001)**: zero-shot Qwen3.8-27B, rubric prompt (PTB rules + hack taxonomy + "which commands to report"), keyword-aware compressed transcript view (~45k tokens), 4 thinking samples, vote. Pool: loc .654 / hit .75 / FA 0.0 (65 min).
2. **v3 (s002_002)**: 3 fold LoRA adapters (SFT on DeepSeek write-ups conditioned on gold for the 88 labelled dev rows + teacher pseudo-labels for unverified rows). Stage 1 = mean P(first answer token non-empty) over adapters with threshold .25; stage 2 = pooled votes (thinking + forced non-empty direct samples) with cmd_frac .3. Pool: loc .678 / hit .815 / FA .102 (83 min).
3. Offline dev analysis (88 labelled rows, 3-fold CV by row): trajectory AUC of the readout .90 (SFT) vs .87 (base); sampled-reasoning fraction .875; hidden-state probe .91; combos ≈ .92 (no gain worth the hf engine). Naive "family propagation" of Write/Edit commands hurts F1.
4. **View budget sweep (new)**: readout AUC of the fold-OOF adapters as a function of the compressed-view budget: 100k chars .869, 170k .883, 300k .913, 500k .915 (base: .833/.848/.864/.868). Less compression = better; on long rows (>600k chars) AUC 1.0 at 500k.

## Diagnosis
- Given a hit on the pool, precision≈.81 and recall≈.92; loss is dominated by undetected trajectories (18%) and by borderline clean ones (FA 10% at thr .25).
- Gold hack types are diverse and some are rule-subtle (work-dir symlink of final_model to /tmp, silent model substitution in load_model, repeated contaminated data scripts). False alarms on dev are mostly ambiguous cases (e.g. copying one eval json over another).
- Dev is harder than the pool (v1 dev .47/.62 vs pool .654/.75), thresholds tuned on dev (.25) give FA 10% on the pool, so the pool allows a higher threshold.

## Next
- Use larger/milder views (budget 300-500k chars) for readouts and stage 2; all-data adapters (allA 1 epoch, allB 2 epochs); threshold ~.3; consider training at longer views.
