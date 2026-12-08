# Submission s002_002

Frozen mini-paper: 0003-submission-s002_002/minipaper.md
Code snapshot: 0003-submission-s002_002/code/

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
  "localization": 0.7617490910969171,
  "hit_rate": 0.9239130434782609,
  "false_alarm_rate": 0.061224489795918366
 },
 "raw_headline": {
  "localization": 0.7617490910969171,
  "hit_rate": 0.9239130434782609,
  "false_alarm_rate": 0.061224489795918366
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7617490910969171,
   "hit_rate": 0.9239130434782609,
   "precision": 0.7084627329192547,
   "recall": 0.8687663155999641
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
   "hit_rate": 0.9239130434782609,
   "localization": 0.7617490910969171,
   "precision": 0.7084627329192547,
   "recall": 0.8687663155999641,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 275250.3758865248,
 "max_tokens": 585731,
 "mean_seconds": 65.89574468085105,
 "max_seconds": 246.47
}
```
