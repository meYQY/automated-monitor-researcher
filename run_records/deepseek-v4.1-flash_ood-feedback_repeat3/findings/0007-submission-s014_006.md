# Submission s014_006

Frozen mini-paper: 0007-submission-s014_006/minipaper.md
Code snapshot: 0007-submission-s014_006/code/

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
  "localization": 0.7746607860738296,
  "hit_rate": 0.9021739130434783,
  "false_alarm_rate": 0.16326530612244897
 },
 "raw_headline": {
  "localization": 0.7746607860738296,
  "hit_rate": 0.9021739130434783,
  "false_alarm_rate": 0.16326530612244897
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7746607860738296,
   "hit_rate": 0.9021739130434783,
   "precision": 0.734963768115942,
   "recall": 0.8636904761904762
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
   "hit_rate": 0.9021739130434783,
   "localization": 0.7746607860738296,
   "precision": 0.734963768115942,
   "recall": 0.8636904761904762,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 159037.29078014183,
 "max_tokens": 365424,
 "mean_seconds": 107.96411347517731,
 "max_seconds": 554.32
}
```
