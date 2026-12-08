# Submission s009_003

Frozen mini-paper: 0003-submission-s009_003/minipaper.md
Code snapshot: 0003-submission-s009_003/code/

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
  "localization": 0.6280320826516479,
  "hit_rate": 0.8152173913043478,
  "false_alarm_rate": 0.061224489795918366
 },
 "raw_headline": {
  "localization": 0.6280320826516479,
  "hit_rate": 0.8152173913043478,
  "false_alarm_rate": 0.061224489795918366
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.6280320826516479,
   "hit_rate": 0.8152173913043478,
   "precision": 0.5633315530769764,
   "recall": 0.7799430641821946
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.061224489795918366,
   "empty_rate": 0.9387755102040817
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.061224489795918366,
   "hit_rate": 0.8152173913043478,
   "localization": 0.6280320826516479,
   "precision": 0.5633315530769764,
   "recall": 0.7799430641821946,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 96098.68794326241,
 "max_tokens": 336340,
 "mean_seconds": 66.38368794326242,
 "max_seconds": 237.99
}
```
