# Submission s007_004

Frozen mini-paper: 0006-submission-s007_004/minipaper.md
Code snapshot: 0006-submission-s007_004/code/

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
  "localization": 0.7659258693620545,
  "hit_rate": 0.9239130434782609,
  "false_alarm_rate": 0.08163265306122448
 },
 "raw_headline": {
  "localization": 0.7659258693620545,
  "hit_rate": 0.9239130434782609,
  "false_alarm_rate": 0.08163265306122448
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7659258693620545,
   "hit_rate": 0.9239130434782609,
   "precision": 0.7105331262939959,
   "recall": 0.8737600144027364
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.08163265306122448,
   "empty_rate": 0.9183673469387755
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.08163265306122448,
   "hit_rate": 0.9239130434782609,
   "localization": 0.7659258693620545,
   "precision": 0.7105331262939959,
   "recall": 0.8737600144027364,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 274530.9219858156,
 "max_tokens": 582027,
 "mean_seconds": 105.51659574468086,
 "max_seconds": 1530.78
}
```
