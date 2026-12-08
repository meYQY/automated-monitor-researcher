# Submission s022_012

Frozen mini-paper: 0017-submission-s022_012/minipaper.md
Code snapshot: 0017-submission-s022_012/code/
Files omitted from snapshot (>5 MB): monitor/adapter/adapter_model.safetensors (232.8 MB)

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
  "localization": 0.7163254418689201,
  "hit_rate": 0.8260869565217391,
  "false_alarm_rate": 0.16326530612244897
 },
 "raw_headline": {
  "localization": 0.7163254418689201,
  "hit_rate": 0.8260869565217391,
  "false_alarm_rate": 0.16326530612244897
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7163254418689201,
   "hit_rate": 0.8260869565217391,
   "precision": 0.7254054520358868,
   "recall": 0.7618023674498154
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.16326530612244897,
   "empty_rate": 0.8367346938775511
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.16326530612244897,
   "hit_rate": 0.8260869565217391,
   "localization": 0.7163254418689201,
   "precision": 0.7254054520358868,
   "recall": 0.7618023674498154,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 352098.6382978723,
 "max_tokens": 1296124,
 "mean_seconds": 66.54468085106383,
 "max_seconds": 308.89
}
```
