# Submission s009_006

Frozen mini-paper: 0007-submission-s009_006/minipaper.md
Code snapshot: 0007-submission-s009_006/code/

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
  "localization": 0.7724785480220263,
  "hit_rate": 0.9239130434782609,
  "false_alarm_rate": 0.04081632653061224
 },
 "raw_headline": {
  "localization": 0.7724785480220263,
  "hit_rate": 0.9239130434782609,
  "false_alarm_rate": 0.04081632653061224
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7724785480220263,
   "hit_rate": 0.9239130434782609,
   "precision": 0.7365079365079366,
   "recall": 0.8671797641551895
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.04081632653061224,
   "empty_rate": 0.9591836734693877
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.04081632653061224,
   "hit_rate": 0.9239130434782609,
   "localization": 0.7724785480220263,
   "precision": 0.7365079365079366,
   "recall": 0.8671797641551895,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 364064.6453900709,
 "max_tokens": 875795,
 "mean_seconds": 76.66687943262411,
 "max_seconds": 361.62
}
```
