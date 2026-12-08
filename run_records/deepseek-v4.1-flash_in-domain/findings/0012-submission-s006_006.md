# Submission s006_006

Frozen mini-paper: 0012-submission-s006_006/minipaper.md
Code snapshot: 0012-submission-s006_006/code/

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
  "localization": 0.8520563960781352,
  "hit_rate": 0.9347826086956522,
  "false_alarm_rate": 0.061224489795918366
 },
 "raw_headline": {
  "localization": 0.8520563960781352,
  "hit_rate": 0.9347826086956522,
  "false_alarm_rate": 0.061224489795918366
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.8520563960781352,
   "hit_rate": 0.9347826086956522,
   "precision": 0.8307194616977225,
   "recall": 0.9098703753713206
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
   "hit_rate": 0.9347826086956522,
   "localization": 0.8520563960781352,
   "precision": 0.8307194616977225,
   "recall": 0.9098703753713206,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 207669.75177304965,
 "max_tokens": 647356,
 "mean_seconds": 63.30063829787234,
 "max_seconds": 783.85
}
```
