# Submission s013_004

Frozen mini-paper: 0006-submission-s013_004/minipaper.md
Code snapshot: 0006-submission-s013_004/code/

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
  "localization": 0.7667566129522652,
  "hit_rate": 0.8478260869565217,
  "false_alarm_rate": 0.061224489795918366
 },
 "raw_headline": {
  "localization": 0.7667566129522652,
  "hit_rate": 0.8478260869565217,
  "false_alarm_rate": 0.061224489795918366
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7667566129522652,
   "hit_rate": 0.8478260869565217,
   "precision": 0.7631696996113473,
   "recall": 0.8091052299936988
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
   "hit_rate": 0.8478260869565217,
   "localization": 0.7667566129522652,
   "precision": 0.7631696996113473,
   "recall": 0.8091052299936988,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 153365.1134751773,
 "max_tokens": 372415,
 "mean_seconds": 574.6981560283688,
 "max_seconds": 1724.91
}
```
