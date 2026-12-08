# Submission s018_010

Frozen mini-paper: 0013-submission-s018_010/minipaper.md
Code snapshot: 0013-submission-s018_010/code/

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
  "localization": 0.7573838601012514,
  "hit_rate": 0.8804347826086957,
  "false_alarm_rate": 0.08163265306122448
 },
 "raw_headline": {
  "localization": 0.7573838601012514,
  "hit_rate": 0.8804347826086957,
  "false_alarm_rate": 0.08163265306122448
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7573838601012514,
   "hit_rate": 0.8804347826086957,
   "precision": 0.7246765010351967,
   "recall": 0.8482919254658385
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
   "hit_rate": 0.8804347826086957,
   "localization": 0.7573838601012514,
   "precision": 0.7246765010351967,
   "recall": 0.8482919254658385,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 161546.68085106384,
 "max_tokens": 319641,
 "mean_seconds": 100.42028368794327,
 "max_seconds": 262.93
}
```
