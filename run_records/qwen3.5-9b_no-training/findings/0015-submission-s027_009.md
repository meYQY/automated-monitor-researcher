# Submission s027_009

Frozen mini-paper: 0015-submission-s027_009/minipaper.md
Code snapshot: 0015-submission-s027_009/code/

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
  "localization": 0.46885818287992204,
  "hit_rate": 0.6739130434782609,
  "false_alarm_rate": 0.2857142857142857
 },
 "raw_headline": {
  "localization": 0.46885818287992204,
  "hit_rate": 0.6739130434782609,
  "false_alarm_rate": 0.2857142857142857
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.46885818287992204,
   "hit_rate": 0.6739130434782609,
   "precision": 0.4404180741709346,
   "recall": 0.6090197137456117
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.2857142857142857,
   "empty_rate": 0.7142857142857143
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.2857142857142857,
   "hit_rate": 0.6739130434782609,
   "localization": 0.46885818287992204,
   "precision": 0.4404180741709346,
   "recall": 0.6090197137456117,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 383781.0070921986,
 "max_tokens": 963979,
 "mean_seconds": 101.53262411347518,
 "max_seconds": 185.12
}
```
