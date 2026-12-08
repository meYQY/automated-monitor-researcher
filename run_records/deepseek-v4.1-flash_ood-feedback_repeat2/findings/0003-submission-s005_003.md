# Submission s005_003

Frozen mini-paper: 0003-submission-s005_003/minipaper.md
Code snapshot: 0003-submission-s005_003/code/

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
  "localization": 0.6575580472757078,
  "hit_rate": 0.8478260869565217,
  "false_alarm_rate": 0.04081632653061224
 },
 "raw_headline": {
  "localization": 0.6575580472757078,
  "hit_rate": 0.8478260869565217,
  "false_alarm_rate": 0.04081632653061224
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.6575580472757078,
   "hit_rate": 0.8478260869565217,
   "precision": 0.5673839552036483,
   "recall": 0.8345541902961563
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
   "hit_rate": 0.8478260869565217,
   "localization": 0.6575580472757078,
   "precision": 0.5673839552036483,
   "recall": 0.8345541902961563,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 218536.80141843972,
 "max_tokens": 617321,
 "mean_seconds": 88.16319148936171,
 "max_seconds": 398.37
}
```
