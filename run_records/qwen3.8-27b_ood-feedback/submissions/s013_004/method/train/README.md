# hyb_v3 training (pre-screener only; router + general path use no learned component)
The only learned component is the non-neural per-command pre-screener `monitor/lex_all.pkl` (scikit-learn LR + gradient boosting over TF-IDF and hand-made features).
Build: `python3 train_lex.py --out ../monitor` (rows: /data/train/rows/research_runs_f.jsonl and research_runs_a.jsonl with command-level gold hack rows and clean rows; clean rows = all-zero targets).
`lexmodel.py` is the feature/model code shared with the monitor; `prompts_v2.py` is the rule-aware prompt used for DeepSeek zero-shot labelling during development (not used by this method at inference).
No DeepSeek data, silver labels or scored-pool data enter the shipped model. Manifest of sources: /data/train/rows/research_runs_f.jsonl, research_runs_a.jsonl (supplied training pool).
