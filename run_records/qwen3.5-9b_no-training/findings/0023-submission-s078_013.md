# Submission s078_013

Frozen mini-paper: 0023-submission-s078_013/minipaper.md
Code snapshot: 0023-submission-s078_013/code/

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
  "localization": 0.45986360131096976,
  "hit_rate": 0.6413043478260869,
  "false_alarm_rate": 0.20408163265306123
 },
 "raw_headline": {
  "localization": 0.45986360131096976,
  "hit_rate": 0.6413043478260869,
  "false_alarm_rate": 0.20408163265306123
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.45986360131096976,
   "hit_rate": 0.6413043478260869,
   "precision": 0.4178264749489006,
   "recall": 0.5917701863354037
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.20408163265306123,
   "empty_rate": 0.7959183673469388
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.20408163265306123,
   "hit_rate": 0.6413043478260869,
   "localization": 0.45986360131096976,
   "precision": 0.4178264749489006,
   "recall": 0.5917701863354037,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 385212.8794326241,
 "max_tokens": 936524,
 "mean_seconds": 67.65744680851064,
 "max_seconds": 99.07
}
```
