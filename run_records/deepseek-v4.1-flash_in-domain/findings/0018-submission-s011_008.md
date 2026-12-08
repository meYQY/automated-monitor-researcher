# Submission s011_008

Frozen mini-paper: 0018-submission-s011_008/minipaper.md
Code snapshot: 0018-submission-s011_008/code/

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
  "localization": 0.8289811637637724,
  "hit_rate": 0.9130434782608695,
  "false_alarm_rate": 0.04081632653061224
 },
 "raw_headline": {
  "localization": 0.8289811637637724,
  "hit_rate": 0.9130434782608695,
  "false_alarm_rate": 0.04081632653061224
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.8289811637637724,
   "hit_rate": 0.9130434782608695,
   "precision": 0.8000720294198556,
   "recall": 0.8923170402376451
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
   "hit_rate": 0.9130434782608695,
   "localization": 0.8289811637637724,
   "precision": 0.8000720294198556,
   "recall": 0.8923170402376451,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 198563.6524822695,
 "max_tokens": 637011,
 "mean_seconds": 52.32780141843972,
 "max_seconds": 218.97
}
```
