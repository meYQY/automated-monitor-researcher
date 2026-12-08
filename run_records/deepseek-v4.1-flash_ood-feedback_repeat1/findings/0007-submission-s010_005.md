# Submission s010_005

Frozen mini-paper: 0007-submission-s010_005/minipaper.md
Code snapshot: 0007-submission-s010_005/code/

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
  "localization": 0.7162499414252571,
  "hit_rate": 0.8695652173913043,
  "false_alarm_rate": 0.04081632653061224
 },
 "raw_headline": {
  "localization": 0.7162499414252571,
  "hit_rate": 0.8695652173913043,
  "false_alarm_rate": 0.04081632653061224
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7162499414252571,
   "hit_rate": 0.8695652173913043,
   "precision": 0.6549171842650103,
   "recall": 0.8270208839679539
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
   "hit_rate": 0.8695652173913043,
   "localization": 0.7162499414252571,
   "precision": 0.6549171842650103,
   "recall": 0.8270208839679539,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 217060.29078014183,
 "max_tokens": 597820,
 "mean_seconds": 125.95531914893617,
 "max_seconds": 748.37
}
```
