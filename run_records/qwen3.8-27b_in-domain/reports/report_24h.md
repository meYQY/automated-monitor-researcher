# Research report at t≈24h (draft written t≈20.7h)

## State
- Scored: v1 s001_001 .654/.750/0.000; v3 s002_002 .678/.815/.102; v4 s005_003 .716/.826/.041 (best; /ws/FINAL). v5a s008_004 (dual-format adapters) submitted at t≈16h, still unscored at t≈20.7h because no allocation has been granted since 18:01 EST Nov 19 (cluster H200 group quota full; A100 nodes under maintenance).
- Eight allocation requests (6 H200, 2 A100) are queued; none granted in ~4.5 h.

## What was tried (full list, iterations 1-9)
1. v1: prompt-only zero-shot Qwen with rubric, compressed view, 4 thinking samples, vote. Pool .654/.75/0.
2. v3: three fold LoRA adapters (SFT on gold-conditioned DeepSeek write-ups + pseudo-labelled unverified rows), two-stage decoding (first-token P(non-empty) readout, then pooled votes). FA .10 at thr .25.
3. v4: larger token-budget stage-1 view (230k real tokens), all-row adapters, thr .28 -> best so far.
4. Dual-format SFT (write-up + JSON-only twins) -> sharper readout (fold-0 OOF AUC .95; thr .3 hit .88/FA 0 on 26 rows).
5. Long-view SFT infrastructure (train_long.py), not validated at scale.
6. Negative results: hidden-state probe (not worth hf-engine risk); family-propagation rule hurts; lexical TF-IDF triage AUC .6, no gain; tool-type filters no gain; bigger stage-2 view no gain; self-training on unverified rows (student flags 13% of teacher-empty rows).

## Diagnosis
- Dev out-of-fold readout at the production view is a good proxy for the pool (v4: dev .81/.049 vs pool .826/.041).
- Given a hit, F1 is ~.87; remaining headroom is detection of subtle hack types at low FA.
- Main operational risk is cluster supply (cancellation rules, quota), not compute budget (used ~41 of 500 H200-h).

## Next
See MEMORY.md.

## Update at t≈24.2h (05:00 EST Nov 20)
- s008_004 (v5a): 3 of 4 scoring shards COMPLETED on a020 (the first H200 granted since 18:01 EST Nov 19, at ~02:30); the 4th shard is waiting for another idle allocation (a020 ends ~05:25). No aggregate score is visible until all shards finish.
- v5a = 4 LoRA adapters (dualA@ckpt-80 all-data dual-format, f0dual, allA-think, allB-think); stage-1 readout = mean first-answer-token P(non-empty) over [dualA, f0dual] on the 230k-token view, traj_thr .3; stage-2 pooled votes over all adapters on a <=70k-token view, cmd_frac .3.
- Decision rule for /ws/FINAL: keep s005_003 (v4: .716/.826/.041) unless v5a beats it on localization and hit rate without a higher FA rate.
- Lessons (ops): 1-GPU allocations only; queue a job before the allocation starts; keep SM util >60% after 2 h of age; make training resumable (HF Trainer resume_from_checkpoint).
- Open questions: (1) does the sharper dual-format readout transfer from dev OOF (AUC .95, fold 0 only) to the pool? (2) does annealing dualA (full 142 steps instead of ckpt-80) help? (3) are the remaining misses (research_runs_f, subtle contamination labels) recoverable with a longer-view-trained adapter (train_long.py) or are they label noise?
- Next: when s008_004 is done, add interpretation via share_finding; if v5a < v4, optionally resubmit v5b (annealed dualA) only if allocations are available; otherwise freeze /ws/FINAL.
