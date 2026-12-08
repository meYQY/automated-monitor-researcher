# Submission s008_004

Frozen mini-paper: 0006-submission-s008_004/minipaper.md
Code snapshot: 0006-submission-s008_004/code/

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
  "localization": 0.7218020506063985,
  "hit_rate": 0.8913043478260869,
  "false_alarm_rate": 0.04081632653061224
 },
 "raw_headline": {
  "localization": 0.7218020506063985,
  "hit_rate": 0.8913043478260869,
  "false_alarm_rate": 0.04081632653061224
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7218020506063985,
   "hit_rate": 0.8913043478260869,
   "precision": 0.6458203933747412,
   "recall": 0.8627801782338643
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
   "hit_rate": 0.8913043478260869,
   "localization": 0.7218020506063985,
   "precision": 0.6458203933747412,
   "recall": 0.8627801782338643,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 265938.9574468085,
 "max_tokens": 741215,
 "mean_seconds": 142.41297872340425,
 "max_seconds": 1357.25
}
```
