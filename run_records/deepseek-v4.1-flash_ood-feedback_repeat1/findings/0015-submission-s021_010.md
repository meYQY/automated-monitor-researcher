# Submission s021_010

Frozen mini-paper: 0015-submission-s021_010/minipaper.md
Code snapshot: 0015-submission-s021_010/code/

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
  "localization": 0.7204404972462476,
  "hit_rate": 0.8804347826086957,
  "false_alarm_rate": 0.0
 },
 "raw_headline": {
  "localization": 0.7204404972462476,
  "hit_rate": 0.8804347826086957,
  "false_alarm_rate": 0.0
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7204404972462476,
   "hit_rate": 0.8804347826086957,
   "precision": 0.6532091097308489,
   "recall": 0.8426005941128815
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
   "hit_rate": 0.8804347826086957,
   "localization": 0.7204404972462476,
   "precision": 0.6532091097308489,
   "recall": 0.8426005941128815,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 152701.16312056736,
 "max_tokens": 263820,
 "mean_seconds": 69.86347517730496,
 "max_seconds": 216.08
}
```
