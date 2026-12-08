# Submission s011_006

Frozen mini-paper: 0009-submission-s011_006/minipaper.md
Code snapshot: 0009-submission-s011_006/code/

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
  "localization": 0.7387726481870942,
  "hit_rate": 0.9021739130434783,
  "false_alarm_rate": 0.02040816326530612
 },
 "raw_headline": {
  "localization": 0.7387726481870942,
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
   "f1": 0.7387726481870942,
   "hit_rate": 0.9021739130434783,
   "precision": 0.6685817805383023,
   "recall": 0.8686875506346207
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
   "localization": 0.7387726481870942,
   "precision": 0.6685817805383023,
   "recall": 0.8686875506346207,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 217292.4609929078,
 "max_tokens": 590503,
 "mean_seconds": 109.31751773049646,
 "max_seconds": 709.93
}
```
