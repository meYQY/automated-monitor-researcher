# Submission s010_007

Frozen mini-paper: 0016-submission-s010_007/minipaper.md
Code snapshot: 0016-submission-s010_007/code/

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
  "localization": 0.8034061033575981,
  "hit_rate": 0.8913043478260869,
  "false_alarm_rate": 0.04081632653061224
 },
 "raw_headline": {
  "localization": 0.8034061033575981,
  "hit_rate": 0.8913043478260869,
  "false_alarm_rate": 0.04081632653061224
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.8034061033575981,
   "hit_rate": 0.8913043478260869,
   "precision": 0.778245184766924,
   "recall": 0.8705891619407687
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.04081632653061224,
   "empty_rate": 0.9591836734693877
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.04081632653061224,
   "hit_rate": 0.8913043478260869,
   "localization": 0.8034061033575981,
   "precision": 0.778245184766924,
   "recall": 0.8705891619407687,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 195059.17021276595,
 "max_tokens": 668777,
 "mean_seconds": 61.00255319148937,
 "max_seconds": 762.7
}
```
