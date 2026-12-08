# Submission s006_003

Frozen mini-paper: 0005-submission-s006_003/minipaper.md
Code snapshot: 0005-submission-s006_003/code/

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
  "localization": 0.7525175911045475,
  "hit_rate": 0.9021739130434783,
  "false_alarm_rate": 0.061224489795918366
 },
 "raw_headline": {
  "localization": 0.7525175911045475,
  "hit_rate": 0.9021739130434783,
  "false_alarm_rate": 0.061224489795918366
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7525175911045475,
   "hit_rate": 0.9021739130434783,
   "precision": 0.6944875776397516,
   "recall": 0.8664033666396616
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.061224489795918366,
   "empty_rate": 0.9387755102040817
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.061224489795918366,
   "hit_rate": 0.9021739130434783,
   "localization": 0.7525175911045475,
   "precision": 0.6944875776397516,
   "recall": 0.8664033666396616,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 279264.12765957444,
 "max_tokens": 769913,
 "mean_seconds": 67.00794326241136,
 "max_seconds": 240.12
}
```
