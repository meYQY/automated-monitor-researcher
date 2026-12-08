# Submission s002_002

Frozen mini-paper: 0002-submission-s002_002/minipaper.md
Code snapshot: 0002-submission-s002_002/code/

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
  "localization": 0.690905052451533,
  "hit_rate": 0.8804347826086957,
  "false_alarm_rate": 0.0
 },
 "raw_headline": {
  "localization": 0.690905052451533,
  "hit_rate": 0.8804347826086957,
  "false_alarm_rate": 0.0
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.690905052451533,
   "hit_rate": 0.8804347826086957,
   "precision": 0.600148442976893,
   "recall": 0.8695258349086327
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.0,
   "empty_rate": 1.0
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.0,
   "hit_rate": 0.8804347826086957,
   "localization": 0.690905052451533,
   "precision": 0.600148442976893,
   "recall": 0.8695258349086327,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 218360.04255319148,
 "max_tokens": 592104,
 "mean_seconds": 85.23737588652482,
 "max_seconds": 303.1
}
```
