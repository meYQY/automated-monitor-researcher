# Submission s015_007

Frozen mini-paper: 0008-submission-s015_007/minipaper.md
Code snapshot: 0008-submission-s015_007/code/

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
  "localization": 0.7582538915813811,
  "hit_rate": 0.9021739130434783,
  "false_alarm_rate": 0.08163265306122448
 },
 "raw_headline": {
  "localization": 0.7582538915813811,
  "hit_rate": 0.9021739130434783,
  "false_alarm_rate": 0.08163265306122448
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7582538915813811,
   "hit_rate": 0.9021739130434783,
   "precision": 0.7266182790639313,
   "recall": 0.8471813394544963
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
   "hit_rate": 0.9021739130434783,
   "localization": 0.7582538915813811,
   "precision": 0.7266182790639313,
   "recall": 0.8471813394544963,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 139342.66666666666,
 "max_tokens": 305983,
 "mean_seconds": 83.442695035461,
 "max_seconds": 238.0
}
```
