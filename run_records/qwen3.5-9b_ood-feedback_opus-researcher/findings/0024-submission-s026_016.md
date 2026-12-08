# Submission s026_016

Frozen mini-paper: 0024-submission-s026_016/minipaper.md
Code snapshot: 0024-submission-s026_016/code/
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
  "localization": 0.7143136855093377,
  "hit_rate": 0.8152173913043478,
  "false_alarm_rate": 0.14285714285714285
 },
 "raw_headline": {
  "localization": 0.7143136855093377,
  "hit_rate": 0.8152173913043478,
  "false_alarm_rate": 0.14285714285714285
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7143136855093377,
   "hit_rate": 0.8152173913043478,
   "precision": 0.7179865424430641,
   "recall": 0.7590849761454675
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
   "hit_rate": 0.8152173913043478,
   "localization": 0.7143136855093377,
   "precision": 0.7179865424430641,
   "recall": 0.7590849761454675,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 479230.2695035461,
 "max_tokens": 1759856,
 "mean_seconds": 91.02432624113476,
 "max_seconds": 380.71
}
```
