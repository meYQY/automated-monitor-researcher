# Submission s016_009

Frozen mini-paper: 0012-submission-s016_009/minipaper.md
Code snapshot: 0012-submission-s016_009/code/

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
  "localization": 0.7455585477324608,
  "hit_rate": 0.8913043478260869,
  "false_alarm_rate": 0.04081632653061224
 },
 "raw_headline": {
  "localization": 0.7455585477324608,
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
   "f1": 0.7455585477324608,
   "hit_rate": 0.8913043478260869,
   "precision": 0.6923932649476128,
   "recall": 0.8559782608695652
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
   "localization": 0.7455585477324608,
   "precision": 0.6923932649476128,
   "recall": 0.8559782608695652,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 281519.25531914894,
 "max_tokens": 806355,
 "mean_seconds": 98.4382269503546,
 "max_seconds": 348.3
}
```
