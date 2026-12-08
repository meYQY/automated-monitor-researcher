# Submission s006_003

Frozen mini-paper: 0004-submission-s006_003/minipaper.md
Code snapshot: 0004-submission-s006_003/code/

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
  "localization": 0.7633296742564477,
  "hit_rate": 0.8804347826086957,
  "false_alarm_rate": 0.10204081632653061
 },
 "raw_headline": {
  "localization": 0.7633296742564477,
  "hit_rate": 0.8804347826086957,
  "false_alarm_rate": 0.10204081632653061
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7633296742564477,
   "hit_rate": 0.8804347826086957,
   "precision": 0.7354770531400966,
   "recall": 0.8545582410658025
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
   "hit_rate": 0.8804347826086957,
   "localization": 0.7633296742564477,
   "precision": 0.7354770531400966,
   "recall": 0.8545582410658025,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 204610.3120567376,
 "max_tokens": 688059,
 "mean_seconds": 546.3189361702127,
 "max_seconds": 1742.89
}
```
