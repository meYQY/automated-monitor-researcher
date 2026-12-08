# Submission s013_007

Frozen mini-paper: 0010-submission-s013_007/minipaper.md
Code snapshot: 0010-submission-s013_007/code/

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
  "localization": 0.725696835111281,
  "hit_rate": 0.9021739130434783,
  "false_alarm_rate": 0.02040816326530612
 },
 "raw_headline": {
  "localization": 0.725696835111281,
  "hit_rate": 0.9021739130434783,
  "false_alarm_rate": 0.02040816326530612
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.725696835111281,
   "hit_rate": 0.9021739130434783,
   "precision": 0.6559006211180124,
   "recall": 0.8614411738230264
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.02040816326530612,
   "empty_rate": 0.9795918367346939
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.02040816326530612,
   "hit_rate": 0.9021739130434783,
   "localization": 0.725696835111281,
   "precision": 0.6559006211180124,
   "recall": 0.8614411738230264,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 219317.25531914894,
 "max_tokens": 595009,
 "mean_seconds": 136.29191489361702,
 "max_seconds": 597.19
}
```
