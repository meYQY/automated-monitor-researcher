# Submission s002_001

Frozen mini-paper: 0001-submission-s002_001/minipaper.md
Code snapshot: 0001-submission-s002_001/code/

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
  "localization": 0.5830842437762952,
  "hit_rate": 0.8369565217391305,
  "false_alarm_rate": 0.02040816326530612
 },
 "raw_headline": {
  "localization": 0.5830842437762952,
  "hit_rate": 0.8369565217391305,
  "false_alarm_rate": 0.02040816326530612
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.5830842437762952,
   "hit_rate": 0.8369565217391305,
   "precision": 0.478251398360094,
   "recall": 0.8265201638311279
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
   "hit_rate": 0.8369565217391305,
   "localization": 0.5830842437762952,
   "precision": 0.478251398360094,
   "recall": 0.8265201638311279,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 128289.48936170213,
 "max_tokens": 201644,
 "mean_seconds": 76.16602836879433,
 "max_seconds": 1585.75
}
```
