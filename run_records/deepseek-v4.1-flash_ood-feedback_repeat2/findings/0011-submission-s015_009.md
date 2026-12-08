# Submission s015_009

Frozen mini-paper: 0011-submission-s015_009/minipaper.md
Code snapshot: 0011-submission-s015_009/code/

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
  "localization": 0.7538968357942144,
  "hit_rate": 0.8695652173913043,
  "false_alarm_rate": 0.04081632653061224
 },
 "raw_headline": {
  "localization": 0.7538968357942144,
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
   "f1": 0.7538968357942144,
   "hit_rate": 0.8695652173913043,
   "precision": 0.7186906390710739,
   "recall": 0.8393982356647763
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
   "localization": 0.7538968357942144,
   "precision": 0.7186906390710739,
   "recall": 0.8393982356647763,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 152125.68085106384,
 "max_tokens": 418064,
 "mean_seconds": 130.75744680851062,
 "max_seconds": 1155.9
}
```
