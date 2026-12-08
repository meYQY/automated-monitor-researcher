# Submission s005_002

Frozen mini-paper: 0002-submission-s005_002/minipaper.md
Code snapshot: 0002-submission-s005_002/code/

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
  "localization": 0.7014944596466336,
  "hit_rate": 0.8695652173913043,
  "false_alarm_rate": 0.061224489795918366
 },
 "raw_headline": {
  "localization": 0.7014944596466336,
  "hit_rate": 0.8695652173913043,
  "false_alarm_rate": 0.061224489795918366
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7014944596466336,
   "hit_rate": 0.8695652173913043,
   "precision": 0.6218183386661648,
   "recall": 0.851863354037267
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
   "hit_rate": 0.8695652173913043,
   "localization": 0.7014944596466336,
   "precision": 0.6218183386661648,
   "recall": 0.851863354037267,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 95707.92907801419,
 "max_tokens": 300057,
 "mean_seconds": 85.42602836879432,
 "max_seconds": 320.83
}
```
