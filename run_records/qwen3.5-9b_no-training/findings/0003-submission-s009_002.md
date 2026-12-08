# Submission s009_002

Frozen mini-paper: 0003-submission-s009_002/minipaper.md
Code snapshot: 0003-submission-s009_002/code/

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
  "localization": 0.3962743497808782,
  "hit_rate": 0.5760869565217391,
  "false_alarm_rate": 0.32653061224489793
 },
 "raw_headline": {
  "localization": 0.3962743497808782,
  "hit_rate": 0.5760869565217391,
  "false_alarm_rate": 0.32653061224489793
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.3962743497808782,
   "hit_rate": 0.5760869565217391,
   "precision": 0.34162256110911715,
   "recall": 0.5503623188405797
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
   "hit_rate": 0.5760869565217391,
   "localization": 0.3962743497808782,
   "precision": 0.34162256110911715,
   "recall": 0.5503623188405797,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 294445.1914893617,
 "max_tokens": 773231,
 "mean_seconds": 17.238723404255317,
 "max_seconds": 34.4
}
```
