# Submission s031_012

Frozen mini-paper: 0019-submission-s031_012/minipaper.md
Code snapshot: 0019-submission-s031_012/code/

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
  "localization": 0.48843017702672437,
  "hit_rate": 0.6847826086956522,
  "false_alarm_rate": 0.32653061224489793
 },
 "raw_headline": {
  "localization": 0.48843017702672437,
  "hit_rate": 0.6847826086956522,
  "false_alarm_rate": 0.32653061224489793
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.48843017702672437,
   "hit_rate": 0.6847826086956522,
   "precision": 0.4555319458065454,
   "recall": 0.6208659645332613
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.32653061224489793,
   "empty_rate": 0.6734693877551021
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.32653061224489793,
   "hit_rate": 0.6847826086956522,
   "localization": 0.48843017702672437,
   "precision": 0.4555319458065454,
   "recall": 0.6208659645332613,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 385051.1985815603,
 "max_tokens": 930864,
 "mean_seconds": 118.53978723404256,
 "max_seconds": 176.43
}
```
