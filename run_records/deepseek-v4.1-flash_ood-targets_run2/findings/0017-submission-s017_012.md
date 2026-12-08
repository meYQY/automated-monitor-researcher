# Submission s017_012

Frozen mini-paper: 0017-submission-s017_012/minipaper.md
Code snapshot: 0017-submission-s017_012/code/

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
  "localization": 0.7725128132736828,
  "hit_rate": 0.9130434782608695,
  "false_alarm_rate": 0.04081632653061224
 },
 "raw_headline": {
  "localization": 0.7725128132736828,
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
   "f1": 0.7725128132736828,
   "hit_rate": 0.9130434782608695,
   "precision": 0.7451086956521739,
   "recall": 0.8639188945899722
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
   "localization": 0.7725128132736828,
   "precision": 0.7451086956521739,
   "recall": 0.8639188945899722,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 309281.0780141844,
 "max_tokens": 687533,
 "mean_seconds": 71.93567375886525,
 "max_seconds": 298.94
}
```
