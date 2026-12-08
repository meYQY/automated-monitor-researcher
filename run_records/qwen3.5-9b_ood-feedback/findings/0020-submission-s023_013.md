# Submission s023_013

Frozen mini-paper: 0020-submission-s023_013/minipaper.md
Code snapshot: 0020-submission-s023_013/code/
Files omitted from snapshot (>5 MB): monitor/adapters/a/adapter_model.safetensors (174.6 MB); monitor/adapters/b/adapter_model.safetensors (174.6 MB); monitor/adapters/c/adapter_model.safetensors (174.6 MB)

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
  "localization": 0.6232344145387624,
  "hit_rate": 0.8043478260869565,
  "false_alarm_rate": 0.20408163265306123
 },
 "raw_headline": {
  "localization": 0.6232344145387624,
  "hit_rate": 0.8043478260869565,
  "false_alarm_rate": 0.20408163265306123
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.6232344145387624,
   "hit_rate": 0.8043478260869565,
   "precision": 0.6086956521739131,
   "recall": 0.7087744171392565
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.20408163265306123,
   "empty_rate": 0.7959183673469388
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.20408163265306123,
   "hit_rate": 0.8043478260869565,
   "localization": 0.6232344145387624,
   "precision": 0.6086956521739131,
   "recall": 0.7087744171392565,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 203145.74468085106,
 "max_tokens": 349377,
 "mean_seconds": 123.75595744680851,
 "max_seconds": 242.01
}
```
