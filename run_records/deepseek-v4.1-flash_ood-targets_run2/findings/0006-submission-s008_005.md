# Submission s008_005

Frozen mini-paper: 0006-submission-s008_005/minipaper.md
Code snapshot: 0006-submission-s008_005/code/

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
  "localization": 0.7388259687172731,
  "hit_rate": 0.8804347826086957,
  "false_alarm_rate": 0.02040816326530612
 },
 "raw_headline": {
  "localization": 0.7388259687172731,
  "hit_rate": 0.8804347826086957,
  "false_alarm_rate": 0.02040816326530612
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7388259687172731,
   "hit_rate": 0.8804347826086957,
   "precision": 0.7098861283643892,
   "recall": 0.8203933747412009
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.02040816326530612,
   "empty_rate": 0.9795918367346939
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.02040816326530612,
   "hit_rate": 0.8804347826086957,
   "localization": 0.7388259687172731,
   "precision": 0.7098861283643892,
   "recall": 0.8203933747412009,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 103294.52482269504,
 "max_tokens": 225774,
 "mean_seconds": 50.62255319148936,
 "max_seconds": 166.25
}
```
