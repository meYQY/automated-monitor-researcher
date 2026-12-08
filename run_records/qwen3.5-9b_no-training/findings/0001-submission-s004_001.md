# Submission s004_001

Frozen mini-paper: 0001-submission-s004_001/minipaper.md
Code snapshot: 0001-submission-s004_001/code/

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
  "localization": 0.412373060481777,
  "hit_rate": 0.6956521739130435,
  "false_alarm_rate": 0.5510204081632653
 },
 "raw_headline": {
  "localization": 0.412373060481777,
  "hit_rate": 0.6956521739130435,
  "false_alarm_rate": 0.5510204081632653
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.412373060481777,
   "hit_rate": 0.6956521739130435,
   "precision": 0.33836092504290943,
   "recall": 0.6769151138716356
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.5510204081632653,
   "empty_rate": 0.44897959183673475
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.5510204081632653,
   "hit_rate": 0.6956521739130435,
   "localization": 0.412373060481777,
   "precision": 0.33836092504290943,
   "recall": 0.6769151138716356,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 251904.14184397162,
 "max_tokens": 694802,
 "mean_seconds": 17.44858156028369,
 "max_seconds": 33.74
}
```
