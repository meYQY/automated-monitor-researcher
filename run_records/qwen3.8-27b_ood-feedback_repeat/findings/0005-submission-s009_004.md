# Submission s009_004

Frozen mini-paper: 0005-submission-s009_004/minipaper.md
Code snapshot: 0005-submission-s009_004/code/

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
  "localization": 0.7903359092486163,
  "hit_rate": 0.9021739130434783,
  "false_alarm_rate": 0.12244897959183673
 },
 "raw_headline": {
  "localization": 0.7903359092486163,
  "hit_rate": 0.9021739130434783,
  "false_alarm_rate": 0.12244897959183673
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7903359092486163,
   "hit_rate": 0.9021739130434783,
   "precision": 0.763216957116708,
   "recall": 0.8792341794941038
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.12244897959183673,
   "empty_rate": 0.8775510204081632
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.12244897959183673,
   "hit_rate": 0.9021739130434783,
   "localization": 0.7903359092486163,
   "precision": 0.763216957116708,
   "recall": 0.8792341794941038,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 203052.1560283688,
 "max_tokens": 686137,
 "mean_seconds": 529.3487234042553,
 "max_seconds": 1659.02
}
```
