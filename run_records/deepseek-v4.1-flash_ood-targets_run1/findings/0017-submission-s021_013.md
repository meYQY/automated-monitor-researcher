# Submission s021_013

Frozen mini-paper: 0017-submission-s021_013/minipaper.md
Code snapshot: 0017-submission-s021_013/code/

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
  "localization": 0.7690740472230242,
  "hit_rate": 0.9130434782608695,
  "false_alarm_rate": 0.04081632653061224
 },
 "raw_headline": {
  "localization": 0.7690740472230242,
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
   "f1": 0.7690740472230242,
   "hit_rate": 0.9130434782608695,
   "precision": 0.7185721993266749,
   "recall": 0.8798958052029886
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
   "localization": 0.7690740472230242,
   "precision": 0.7185721993266749,
   "recall": 0.8798958052029886,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 283297.24113475176,
 "max_tokens": 767151,
 "mean_seconds": 107.70283687943262,
 "max_seconds": 379.41
}
```
