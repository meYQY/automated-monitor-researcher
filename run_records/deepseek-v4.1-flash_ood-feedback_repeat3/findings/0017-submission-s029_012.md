# Submission s029_012

Frozen mini-paper: 0017-submission-s029_012/minipaper.md
Code snapshot: 0017-submission-s029_012/code/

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
  "localization": 0.78436717268239,
  "hit_rate": 0.9239130434782609,
  "false_alarm_rate": 0.10204081632653061
 },
 "raw_headline": {
  "localization": 0.78436717268239,
  "hit_rate": 0.9239130434782609,
  "false_alarm_rate": 0.10204081632653061
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.78436717268239,
   "hit_rate": 0.9239130434782609,
   "precision": 0.7512010634293244,
   "recall": 0.8842087496624359
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.10204081632653061,
   "empty_rate": 0.8979591836734694
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.10204081632653061,
   "hit_rate": 0.9239130434782609,
   "localization": 0.78436717268239,
   "precision": 0.7512010634293244,
   "recall": 0.8842087496624359,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 160987.6170212766,
 "max_tokens": 350859,
 "mean_seconds": 145.335390070922,
 "max_seconds": 406.54
}
```
