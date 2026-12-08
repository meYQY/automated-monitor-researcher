# Submission s001_001

Frozen mini-paper: 0001-submission-s001_001/minipaper.md
Code snapshot: 0001-submission-s001_001/code/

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
  "localization": 0.6547275491257997,
  "hit_rate": 0.8586956521739131,
  "false_alarm_rate": 0.08163265306122448
 },
 "raw_headline": {
  "localization": 0.6547275491257997,
  "hit_rate": 0.8586956521739131,
  "false_alarm_rate": 0.08163265306122448
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.6547275491257997,
   "hit_rate": 0.8586956521739131,
   "precision": 0.5623745216136521,
   "recall": 0.840382797731569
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
   "hit_rate": 0.8586956521739131,
   "localization": 0.6547275491257997,
   "precision": 0.5623745216136521,
   "recall": 0.840382797731569,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 69877.24822695035,
 "max_tokens": 192192,
 "mean_seconds": 54.25170212765957,
 "max_seconds": 231.84
}
```
