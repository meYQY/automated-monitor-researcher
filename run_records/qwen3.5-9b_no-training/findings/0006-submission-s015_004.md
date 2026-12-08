# Submission s015_004

Frozen mini-paper: 0006-submission-s015_004/minipaper.md
Code snapshot: 0006-submission-s015_004/code/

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
  "localization": 0.4366467349076045,
  "hit_rate": 0.6195652173913043,
  "false_alarm_rate": 0.2653061224489796
 },
 "raw_headline": {
  "localization": 0.4366467349076045,
  "hit_rate": 0.6195652173913043,
  "false_alarm_rate": 0.2653061224489796
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.4366467349076045,
   "hit_rate": 0.6195652173913043,
   "precision": 0.4036152634550804,
   "recall": 0.567353047078945
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.2653061224489796,
   "empty_rate": 0.7346938775510203
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.2653061224489796,
   "hit_rate": 0.6195652173913043,
   "localization": 0.4366467349076045,
   "precision": 0.4036152634550804,
   "recall": 0.567353047078945,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 380307.1205673759,
 "max_tokens": 931686,
 "mean_seconds": 67.2154609929078,
 "max_seconds": 99.17
}
```
