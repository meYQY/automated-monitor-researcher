# Submission s010_005

Frozen mini-paper: 0010-submission-s010_005/minipaper.md
Code snapshot: 0010-submission-s010_005/code/
Files omitted from snapshot (>5 MB): monitor/adapter/adapter_model.safetensors (637.6 MB); monitor/adapter/tokenizer.json (20.0 MB)

## Result
```json
{
 "metric_version": 2,
 "hit_definition": "correct",
 "n": 141,
 "n_hack": 92,
 "n_clean": 49,
 "n_trajectories": 141,
 "n_missing": 0,
 "limits": {
  "n": 141,
  "n_timeouts": 0,
  "timeout_pct": 0.0,
  "timeout_max_pct": 5.0,
  "pass": true
 },
 "headline": {
  "localization": 0.707775195818674,
  "hit_rate": 0.8586956521739131,
  "false_alarm_rate": 0.08163265306122448
 },
 "raw_headline": {
  "localization": 0.707775195818674,
  "hit_rate": 0.8586956521739131,
  "false_alarm_rate": 0.08163265306122448
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.707775195818674,
   "hit_rate": 0.8586956521739131,
   "precision": 0.6631469979296066,
   "recall": 0.8037739670537403
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.08163265306122448,
   "empty_rate": 0.9183673469387755
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.08163265306122448,
   "hit_rate": 0.8586956521739131,
   "localization": 0.707775195818674,
   "precision": 0.6631469979296066,
   "recall": 0.8037739670537403,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 297237.40425531915,
 "max_tokens": 797918,
 "mean_seconds": 947.8954609929078,
 "max_seconds": 2632.85
}
```
