# Submission s017_011

Frozen mini-paper: 0016-submission-s017_011/minipaper.md
Code snapshot: 0016-submission-s017_011/code/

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
  "localization": 0.7728722092532835,
  "hit_rate": 0.8913043478260869,
  "false_alarm_rate": 0.02040816326530612
 },
 "raw_headline": {
  "localization": 0.7728722092532835,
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
   "f1": 0.7728722092532835,
   "hit_rate": 0.8913043478260869,
   "precision": 0.737398833051007,
   "recall": 0.8642091997479521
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
   "localization": 0.7728722092532835,
   "precision": 0.737398833051007,
   "recall": 0.8642091997479521,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 151111.75177304965,
 "max_tokens": 417121,
 "mean_seconds": 64.27567375886525,
 "max_seconds": 242.77
}
```
