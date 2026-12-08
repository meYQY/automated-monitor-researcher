# Submission s016_008

Frozen mini-paper: 0010-submission-s016_008/minipaper.md
Code snapshot: 0010-submission-s016_008/code/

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
  "localization": 0.7536421084369892,
  "hit_rate": 0.8913043478260869,
  "false_alarm_rate": 0.10204081632653061
 },
 "raw_headline": {
  "localization": 0.7536421084369892,
  "hit_rate": 0.8913043478260869,
  "false_alarm_rate": 0.10204081632653061
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7536421084369892,
   "hit_rate": 0.8913043478260869,
   "precision": 0.7349829819938516,
   "recall": 0.8379422090197137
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
   "hit_rate": 0.8913043478260869,
   "localization": 0.7536421084369892,
   "precision": 0.7349829819938516,
   "recall": 0.8379422090197137,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 161099.2695035461,
 "max_tokens": 301111,
 "mean_seconds": 106.42900709219857,
 "max_seconds": 275.51
}
```
