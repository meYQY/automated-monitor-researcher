# Submission s018_005

Frozen mini-paper: 0007-submission-s018_005/minipaper.md
Code snapshot: 0007-submission-s018_005/code/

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
  "localization": 0.42140860347382086,
  "hit_rate": 0.5978260869565217,
  "false_alarm_rate": 0.14285714285714285
 },
 "raw_headline": {
  "localization": 0.42140860347382086,
  "hit_rate": 0.5978260869565217,
  "false_alarm_rate": 0.14285714285714285
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.42140860347382086,
   "hit_rate": 0.5978260869565217,
   "precision": 0.39395185922645876,
   "recall": 0.5501429021514087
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
   "hit_rate": 0.5978260869565217,
   "localization": 0.42140860347382086,
   "precision": 0.39395185922645876,
   "recall": 0.5501429021514087,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 384052.4964539007,
 "max_tokens": 967970,
 "mean_seconds": 112.04368794326241,
 "max_seconds": 304.26
}
```
