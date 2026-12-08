# Submission s014_010

Frozen mini-paper: 0013-submission-s014_010/minipaper.md
Code snapshot: 0013-submission-s014_010/code/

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
  "localization": 0.7849269769501186,
  "hit_rate": 0.9021739130434783,
  "false_alarm_rate": 0.02040816326530612
 },
 "raw_headline": {
  "localization": 0.7849269769501186,
  "hit_rate": 0.9021739130434783,
  "false_alarm_rate": 0.02040816326530612
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7849269769501186,
   "hit_rate": 0.9021739130434783,
   "precision": 0.7504140786749482,
   "recall": 0.8691016293095689
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.02040816326530612,
   "empty_rate": 0.9795918367346939
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.02040816326530612,
   "hit_rate": 0.9021739130434783,
   "localization": 0.7849269769501186,
   "precision": 0.7504140786749482,
   "recall": 0.8691016293095689,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 316927.87234042556,
 "max_tokens": 762112,
 "mean_seconds": 66.75148936170213,
 "max_seconds": 213.06
}
```
