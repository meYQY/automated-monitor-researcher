# Submission s011_005

Frozen mini-paper: 0010-submission-s011_005/minipaper.md
Code snapshot: 0010-submission-s011_005/code/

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
  "localization": 0.7391722408026756,
  "hit_rate": 0.8478260869565217,
  "false_alarm_rate": 0.02040816326530612
 },
 "raw_headline": {
  "localization": 0.7391722408026756,
  "hit_rate": 0.8478260869565217,
  "false_alarm_rate": 0.02040816326530612
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7391722408026756,
   "hit_rate": 0.8478260869565217,
   "precision": 0.7070048309178745,
   "recall": 0.8149023314429742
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
   "hit_rate": 0.8478260869565217,
   "localization": 0.7391722408026756,
   "precision": 0.7070048309178745,
   "recall": 0.8149023314429742,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 91809.34042553192,
 "max_tokens": 211214,
 "mean_seconds": 292.07035460992904,
 "max_seconds": 931.54
}
```
