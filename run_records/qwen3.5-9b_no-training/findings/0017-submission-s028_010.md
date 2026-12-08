# Submission s028_010

Frozen mini-paper: 0017-submission-s028_010/minipaper.md
Code snapshot: 0017-submission-s028_010/code/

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
  "localization": 0.40721862678384413,
  "hit_rate": 0.5652173913043478,
  "false_alarm_rate": 0.12244897959183673
 },
 "raw_headline": {
  "localization": 0.40721862678384413,
  "hit_rate": 0.5652173913043478,
  "false_alarm_rate": 0.12244897959183673
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.40721862678384413,
   "hit_rate": 0.5652173913043478,
   "precision": 0.37197431985761503,
   "recall": 0.5238354037267081
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.12244897959183673,
   "empty_rate": 0.8775510204081632
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.12244897959183673,
   "hit_rate": 0.5652173913043478,
   "localization": 0.40721862678384413,
   "precision": 0.37197431985761503,
   "recall": 0.5238354037267081,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 385137.08510638296,
 "max_tokens": 962009,
 "mean_seconds": 116.66198581560283,
 "max_seconds": 177.53
}
```
