# Submission s013_005

Frozen mini-paper: 0006-submission-s013_005/minipaper.md
Code snapshot: 0006-submission-s013_005/code/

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
  "localization": 0.7569282770369727,
  "hit_rate": 0.8804347826086957,
  "false_alarm_rate": 0.12244897959183673
 },
 "raw_headline": {
  "localization": 0.7569282770369727,
  "hit_rate": 0.8804347826086957,
  "false_alarm_rate": 0.12244897959183673
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7569282770369727,
   "hit_rate": 0.8804347826086957,
   "precision": 0.7355201863354037,
   "recall": 0.8392339544513459
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.12244897959183673,
   "empty_rate": 0.8775510204081632
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.12244897959183673,
   "hit_rate": 0.8804347826086957,
   "localization": 0.7569282770369727,
   "precision": 0.7355201863354037,
   "recall": 0.8392339544513459,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 156960.83687943264,
 "max_tokens": 283603,
 "mean_seconds": 98.97574468085107,
 "max_seconds": 348.71
}
```
