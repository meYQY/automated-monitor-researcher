# Submission s016_008

Frozen mini-paper: 0012-submission-s016_008/minipaper.md
Code snapshot: 0012-submission-s016_008/code/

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
  "localization": 0.723890880430151,
  "hit_rate": 0.8913043478260869,
  "false_alarm_rate": 0.02040816326530612
 },
 "raw_headline": {
  "localization": 0.723890880430151,
  "hit_rate": 0.8913043478260869,
  "false_alarm_rate": 0.02040816326530612
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.723890880430151,
   "hit_rate": 0.8913043478260869,
   "precision": 0.6493400621118013,
   "recall": 0.8620037807183365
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
   "hit_rate": 0.8913043478260869,
   "localization": 0.723890880430151,
   "precision": 0.6493400621118013,
   "recall": 0.8620037807183365,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 153567.0070921986,
 "max_tokens": 307106,
 "mean_seconds": 114.67801418439717,
 "max_seconds": 502.77
}
```
