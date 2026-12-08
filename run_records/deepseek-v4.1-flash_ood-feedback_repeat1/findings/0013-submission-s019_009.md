# Submission s019_009

Frozen mini-paper: 0013-submission-s019_009/minipaper.md
Code snapshot: 0013-submission-s019_009/code/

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
  "localization": 0.6901592738724576,
  "hit_rate": 0.8478260869565217,
  "false_alarm_rate": 0.0
 },
 "raw_headline": {
  "localization": 0.6901592738724576,
  "hit_rate": 0.8478260869565217,
  "false_alarm_rate": 0.0
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.6901592738724576,
   "hit_rate": 0.8478260869565217,
   "precision": 0.6306547619047619,
   "recall": 0.8075265550454587
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.0,
   "empty_rate": 1.0
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.0,
   "hit_rate": 0.8478260869565217,
   "localization": 0.6901592738724576,
   "precision": 0.6306547619047619,
   "recall": 0.8075265550454587,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 152337.36170212767,
 "max_tokens": 265394,
 "mean_seconds": 105.79602836879432,
 "max_seconds": 1317.72
}
```
