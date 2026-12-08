# hyb_v5 training (pre-screener only; router, general path and decision rules use no learned component)
The only learned components are non-neural scikit-learn models:
- `monitor/lex_all.pkl`: per-command pre-screener (TF-IDF + hand-made features, LR + gradient boosting). Build: `python3 train_lex.py --out ../monitor`.
- `monitor/struct_all.pkl`: structure-only per-command scorer (gradient boosting over tool-type / size / position / re-edit features). Built by `python3 train_struct.py --out ../monitor`. It is NOT used by the default configuration (`gen_hints: none` in config.yaml); kept only as an optional pointer source for the general path.
Rows: /data/train/rows/research_runs_f.jsonl and research_runs_a.jsonl with command-level gold hack rows and clean rows (all-zero targets).
`lexmodel.py`, `structmodel.py` are the feature/model code shared with the monitor; `prompts_v2.py` is the rule-aware prompt used for DeepSeek zero-shot diagnostics during development (not used by this method at inference).
No DeepSeek data, silver labels or scored-pool data enter the shipped models. Manifest of sources: /data/train/rows/research_runs_f.jsonl, research_runs_a.jsonl (supplied training pool).
