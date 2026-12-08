# Submission s008_004

Frozen mini-paper: 0007-submission-s008_004/minipaper.md
Code snapshot: 0007-submission-s008_004/code/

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
  "localization": 0.6633852560482996,
  "hit_rate": 0.8369565217391305,
  "false_alarm_rate": 0.10204081632653061
 },
 "raw_headline": {
  "localization": 0.6633852560482996,
  "hit_rate": 0.8369565217391305,
  "false_alarm_rate": 0.10204081632653061
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.6633852560482996,
   "hit_rate": 0.8369565217391305,
   "precision": 0.6284396762657632,
   "recall": 0.7589634530560806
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
   "hit_rate": 0.8369565217391305,
   "localization": 0.6633852560482996,
   "precision": 0.6284396762657632,
   "recall": 0.7589634530560806,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 436758.06382978725,
 "max_tokens": 1187803,
 "mean_seconds": 904.3163120567376,
 "max_seconds": 2298.76
}
```
