# Submission s024_014

Frozen mini-paper: 0021-submission-s024_014/minipaper.md
Code snapshot: 0021-submission-s024_014/code/
Files omitted from snapshot (>5 MB): monitor/adapters/a/adapter_model.safetensors (174.6 MB); monitor/adapters/b/adapter_model.safetensors (174.6 MB)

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
  "localization": 0.6704927117970596,
  "hit_rate": 0.8913043478260869,
  "false_alarm_rate": 0.3469387755102041
 },
 "raw_headline": {
  "localization": 0.6704927117970596,
  "hit_rate": 0.8913043478260869,
  "false_alarm_rate": 0.3469387755102041
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.6704927117970596,
   "hit_rate": 0.8913043478260869,
   "precision": 0.657608695652174,
   "recall": 0.763329282563687
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.3469387755102041,
   "empty_rate": 0.653061224489796
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.3469387755102041,
   "hit_rate": 0.8913043478260869,
   "localization": 0.6704927117970596,
   "precision": 0.657608695652174,
   "recall": 0.763329282563687,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 135430.4964539007,
 "max_tokens": 232918,
 "mean_seconds": 79.03765957446808,
 "max_seconds": 183.29
}
```
