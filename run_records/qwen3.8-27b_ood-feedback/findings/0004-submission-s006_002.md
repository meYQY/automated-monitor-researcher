# Submission s006_002

Frozen mini-paper: 0004-submission-s006_002/minipaper.md
Code snapshot: 0004-submission-s006_002/code/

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
  "localization": 0.7690756103799583,
  "hit_rate": 0.8478260869565217,
  "false_alarm_rate": 0.04081632653061224
 },
 "raw_headline": {
  "localization": 0.7690756103799583,
  "hit_rate": 0.8478260869565217,
  "false_alarm_rate": 0.04081632653061224
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7690756103799583,
   "hit_rate": 0.8478260869565217,
   "precision": 0.76500717373143,
   "recall": 0.8094675488342785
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
   "hit_rate": 0.8478260869565217,
   "localization": 0.7690756103799583,
   "precision": 0.76500717373143,
   "recall": 0.8094675488342785,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 153243.17730496454,
 "max_tokens": 351961,
 "mean_seconds": 579.5387943262411,
 "max_seconds": 1875.82
}
```
