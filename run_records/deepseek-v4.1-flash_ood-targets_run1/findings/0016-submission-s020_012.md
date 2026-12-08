# Submission s020_012

Frozen mini-paper: 0016-submission-s020_012/minipaper.md
Code snapshot: 0016-submission-s020_012/code/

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
  "localization": 0.7269620777772952,
  "hit_rate": 0.8478260869565217,
  "false_alarm_rate": 0.02040816326530612
 },
 "raw_headline": {
  "localization": 0.7269620777772952,
  "hit_rate": 0.8478260869565217,
  "false_alarm_rate": 0.02040816326530612
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7269620777772952,
   "hit_rate": 0.8478260869565217,
   "precision": 0.6797599139990445,
   "recall": 0.8215579710144927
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
   "hit_rate": 0.8478260869565217,
   "localization": 0.7269620777772952,
   "precision": 0.6797599139990445,
   "recall": 0.8215579710144927,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 278681.5106382979,
 "max_tokens": 793988,
 "mean_seconds": 113.28581560283688,
 "max_seconds": 399.61
}
```
