# Submission s019_011

Frozen mini-paper: 0014-submission-s019_011/minipaper.md
Code snapshot: 0014-submission-s019_011/code/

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
  "localization": 0.7744160624528496,
  "hit_rate": 0.9239130434782609,
  "false_alarm_rate": 0.08163265306122448
 },
 "raw_headline": {
  "localization": 0.7744160624528496,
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
   "f1": 0.7744160624528496,
   "hit_rate": 0.9239130434782609,
   "precision": 0.733125901875902,
   "recall": 0.8759620577909802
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
   "localization": 0.7744160624528496,
   "precision": 0.733125901875902,
   "recall": 0.8759620577909802,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 280180.7304964539,
 "max_tokens": 722836,
 "mean_seconds": 109.94673758865248,
 "max_seconds": 364.52
}
```
