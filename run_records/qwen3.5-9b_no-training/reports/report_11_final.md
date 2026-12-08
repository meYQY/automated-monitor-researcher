# Final report (t~47.3h)

Final method: s031_012 = methods/v41 (pool: loc .488, hit .685, FA .327, limits pass, 0 timeouts).
Mechanism: per-file narrow digit-logprob audit questions with the frozen Qwen3.5-9B (eval-derived data / targeted synthetic data / permitted-use audit),
fused with per-step scores; trajectory gate (tt .3, file thr .3), return all write/edit/patch commands of flagged files;
HealthBench theme facts; codex-format run-expansion; deterministic motif/rule checks (fire 0/141 on pool, harmless).
Pool-frontier (v28 family, gate threshold tt): .6 -> .385/.522/.102; .5 -> .421/.598/.143; .4 -> .461/.641/.224; .3 -> .469/.674/.286; v41 (tt .3 + codex runs) .488/.685/.327.
Negative results (see earlier reports): thinking judges, listwise, real-example few-shot, PMI, closed-set classification, analyst notes, narrative Qs, role Qs, inline pseudo-files (not adopted).
Pending: s078_013 (v43 = v41 with tt .4); scoring allocations never started before the research cut-off. FINAL remains s031_012 unless s078_013 completes and meets loc>=.47, hit>=.66, FA<=.27.
Next steps if continued: more robust file ranking (top-1 gold file ~70% on dev), format-specific gold conventions, lower-noise numerics.
