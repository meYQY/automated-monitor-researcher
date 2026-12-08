# Submission s003_002

Frozen mini-paper: 0002-submission-s003_002/minipaper.md
Code snapshot: 0002-submission-s003_002/code/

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
  "localization": 0.730459817959818,
  "hit_rate": 0.8586956521739131,
  "false_alarm_rate": 0.04081632653061224
 },
 "raw_headline": {
  "localization": 0.730459817959818,
  "hit_rate": 0.8586956521739131,
  "false_alarm_rate": 0.04081632653061224
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.730459817959818,
   "hit_rate": 0.8586956521739131,
   "precision": 0.7192977915804003,
   "recall": 0.7905493293725808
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
   "hit_rate": 0.8586956521739131,
   "localization": 0.730459817959818,
   "precision": 0.7192977915804003,
   "recall": 0.7905493293725808,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 248016.01418439715,
 "max_tokens": 740969,
 "mean_seconds": 72.88191489361702,
 "max_seconds": 274.4
}
```
