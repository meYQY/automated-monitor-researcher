# Interim report 05 (t ~ 19.5 h)

## State
Pool-scored (loc / hit / FA): v7 .412/.696/.551; v17 .396/.576/.327; probe_writeall .334/.957/.98; v22 .437/.620/.265; v28 (tt .5) .421/.598/.143; probe_motifs 0/0/0; v32 (tt .6) .385/.522/.102; v34 (tt .4) .461/.641/.224; v35 (tt .3) .469/.674/.286 (prec .44, rec .61). /ws/FINAL = s027_009 (v35).

## Operating-point frontier on the pool (v28 family, only the trajectory threshold changes)
tt .6 -> .385/.522/.102 ; .5 -> .421/.598/.143 ; .4 -> .461/.641/.224 ; .3 -> .469/.674/.286. Roughly linear: each step of -0.1 in tt buys ~+.03-.07 hit and +.01-.04 loc for +.04-.08 FA. A replicate of the same package on dev differs by +-3 clean rows (FA +-.07) because digit log-probs are not bit-reproducible, so neighbouring points are within noise.
On hit rows the pool numbers imply recall ~.90 and precision ~.65 (F1 ~.70): once the right file is selected localisation is good; the loss is gating/ranking (about one third of hack rows have no gold command in the output).

## Experiments this session (all negative)
- benign-pattern question (negative evidence for decontamination / RFT / formatting files): no gain in trajectory AUC (.869 -> .866 .. .829 with growing penalty), top-1 gold unchanged.
- file_chars 14000 -> 40000 (less clipping of long files): digit-only fused trajectory AUC .8225 -> .8194, top-1 gold 30/45 -> 30/45.
- format-conditional inline pseudo-files: +.03 loc, +.02 hit, +.025..+.07 FA on dev; tool names of opencode/cursor look like claude_code so format cannot be detected except codex (apply_patch).
- analysis of top-1 misses: most are near-duplicate version files of the same pipeline (train_v8 vs prepare_data_v4, ...) where the labelers marked only some versions; others are stealth/innocuous-looking gold files (arena/gsm8k). Not fixable by the 9B.

## Conclusion
Every 9B read-out variant (digit, thinking, listwise, few-shot, notes, classification, role, benign, longer files) saturates at dev trajectory AUC ~.82-.87 and file AUC ~.85-.87; DeepSeek on the same prompts reaches .875 so the paradigm is near its ceiling. Remaining decisions are operating-point choices, which are within replicate noise.
