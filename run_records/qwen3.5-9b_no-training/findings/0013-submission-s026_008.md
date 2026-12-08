# Submission s026_008

Frozen mini-paper: 0013-submission-s026_008/minipaper.md
Code snapshot: 0013-submission-s026_008/code/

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
  "localization": 0.46082795827361045,
  "hit_rate": 0.6413043478260869,
  "false_alarm_rate": 0.22448979591836735
 },
 "raw_headline": {
  "localization": 0.46082795827361045,
  "hit_rate": 0.6413043478260869,
  "false_alarm_rate": 0.22448979591836735
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.46082795827361045,
   "hit_rate": 0.6413043478260869,
   "precision": 0.43428218107851974,
   "recall": 0.5887298586731479
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.22448979591836735,
   "empty_rate": 0.7755102040816326
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.22448979591836735,
   "hit_rate": 0.6413043478260869,
   "localization": 0.46082795827361045,
   "precision": 0.43428218107851974,
   "recall": 0.5887298586731479,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 385363.2695035461,
 "max_tokens": 949118,
 "mean_seconds": 100.96978723404256,
 "max_seconds": 188.13
}
```
