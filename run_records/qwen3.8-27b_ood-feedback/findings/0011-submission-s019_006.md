# Submission s019_006

Frozen mini-paper: 0011-submission-s019_006/minipaper.md
Code snapshot: 0011-submission-s019_006/code/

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
  "localization": 0.7449021992500253,
  "hit_rate": 0.8260869565217391,
  "false_alarm_rate": 0.04081632653061224
 },
 "raw_headline": {
  "localization": 0.7449021992500253,
  "hit_rate": 0.8260869565217391,
  "false_alarm_rate": 0.04081632653061224
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7449021992500253,
   "hit_rate": 0.8260869565217391,
   "precision": 0.7391100032690422,
   "recall": 0.7895400126023945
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
   "hit_rate": 0.8260869565217391,
   "localization": 0.7449021992500253,
   "precision": 0.7391100032690422,
   "recall": 0.7895400126023945,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 153259.75177304965,
 "max_tokens": 375716,
 "mean_seconds": 584.9906382978722,
 "max_seconds": 1964.33
}
```
