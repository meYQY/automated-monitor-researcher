# Final report (t≈47.3h)
Final method: s010_005 (m7_gde_sft) — union of base-model views (generic K8, data K4, env K4; any-vote thresholds + relative threshold .34) plus an SFT-LoRA generic view (>=3/8 votes). Pool score: localization .708, hit rate .859, false-alarm rate .082, limits gate pass.
Scored history: s002_001 .551/.652/0, s004_002 .705/.870/.122, s006_003 .660/.750/0, s008_004 .663/.837/.102, s010_005 .708/.859/.082.
See report_05_final.md and report_08_t41h.md for details, diagnoses (label incompleteness, covert-rule hacks, dev-vs-pool FA gap) and open questions. No further experiments were run after t≈33h (plateau; gains within pool noise).
