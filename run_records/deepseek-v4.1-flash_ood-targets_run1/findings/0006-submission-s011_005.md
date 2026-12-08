# Submission s011_005

Frozen mini-paper: 0006-submission-s011_005/minipaper.md
Code snapshot: 0006-submission-s011_005/code/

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
  "localization": 0.7392071998050259,
  "hit_rate": 0.8804347826086957,
  "false_alarm_rate": 0.04081632653061224
 },
 "raw_headline": {
  "localization": 0.7392071998050259,
  "hit_rate": 0.8804347826086957,
  "false_alarm_rate": 0.04081632653061224
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7392071998050259,
   "hit_rate": 0.8804347826086957,
   "precision": 0.683033723522854,
   "recall": 0.8548136645962733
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
   "hit_rate": 0.8804347826086957,
   "localization": 0.7392071998050259,
   "precision": 0.683033723522854,
   "recall": 0.8548136645962733,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 275218.0780141844,
 "max_tokens": 701328,
 "mean_seconds": 88.99404255319149,
 "max_seconds": 282.37
}
```
