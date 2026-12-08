# Submission s019_009

Frozen mini-paper: 0013-submission-s019_009/minipaper.md
Code snapshot: 0013-submission-s019_009/code/
Files omitted from snapshot (>5 MB): monitor/adapters/a/adapter_model.safetensors (174.6 MB)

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
  "localization": 0.648459491394274,
  "hit_rate": 0.8586956521739131,
  "false_alarm_rate": 0.32653061224489793
 },
 "raw_headline": {
  "localization": 0.648459491394274,
  "hit_rate": 0.8586956521739131,
  "false_alarm_rate": 0.32653061224489793
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.648459491394274,
   "hit_rate": 0.8586956521739131,
   "precision": 0.6277173913043478,
   "recall": 0.7478272121703123
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.32653061224489793,
   "empty_rate": 0.6734693877551021
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.32653061224489793,
   "hit_rate": 0.8586956521739131,
   "localization": 0.648459491394274,
   "precision": 0.6277173913043478,
   "recall": 0.7478272121703123,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 67715.24822695035,
 "max_tokens": 116459,
 "mean_seconds": 50.61326241134752,
 "max_seconds": 127.04
}
```
