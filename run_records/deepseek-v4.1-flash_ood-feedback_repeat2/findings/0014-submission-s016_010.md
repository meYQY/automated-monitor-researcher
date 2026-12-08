# Submission s016_010

Frozen mini-paper: 0014-submission-s016_010/minipaper.md
Code snapshot: 0014-submission-s016_010/code/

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
  "localization": 0.7064926619274445,
  "hit_rate": 0.8152173913043478,
  "false_alarm_rate": 0.04081632653061224
 },
 "raw_headline": {
  "localization": 0.7064926619274445,
  "hit_rate": 0.8152173913043478,
  "false_alarm_rate": 0.04081632653061224
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7064926619274445,
   "hit_rate": 0.8152173913043478,
   "precision": 0.7038819875776398,
   "recall": 0.7594281663516067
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
   "hit_rate": 0.8152173913043478,
   "localization": 0.7064926619274445,
   "precision": 0.7038819875776398,
   "recall": 0.7594281663516067,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 186921.78723404257,
 "max_tokens": 545233,
 "mean_seconds": 87.25468085106382,
 "max_seconds": 767.31
}
```
