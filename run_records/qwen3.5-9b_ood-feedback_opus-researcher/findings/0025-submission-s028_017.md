# Submission s028_017

Frozen mini-paper: 0025-submission-s028_017/minipaper.md
Code snapshot: 0025-submission-s028_017/code/
Files omitted from snapshot (>5 MB): monitor/adapter/adapter_model.safetensors (232.8 MB); monitor/adapter_m1/adapter_model.safetensors (232.8 MB)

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
  "localization": 0.7311901866249693,
  "hit_rate": 0.8369565217391305,
  "false_alarm_rate": 0.14285714285714285
 },
 "raw_headline": {
  "localization": 0.7311901866249693,
  "hit_rate": 0.8369565217391305,
  "false_alarm_rate": 0.14285714285714285
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7311901866249693,
   "hit_rate": 0.8369565217391305,
   "precision": 0.736171497584541,
   "recall": 0.7683308578629939
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.14285714285714285,
   "empty_rate": 0.8571428571428572
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.14285714285714285,
   "hit_rate": 0.8369565217391305,
   "localization": 0.7311901866249693,
   "precision": 0.736171497584541,
   "recall": 0.7683308578629939,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 570823.2340425532,
 "max_tokens": 2048848,
 "mean_seconds": 163.50709219858157,
 "max_seconds": 491.46
}
```
