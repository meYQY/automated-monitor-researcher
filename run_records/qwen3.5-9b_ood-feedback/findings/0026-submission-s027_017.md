# Submission s027_017

Frozen mini-paper: 0026-submission-s027_017/minipaper.md
Code snapshot: 0026-submission-s027_017/code/
Files omitted from snapshot (>5 MB): monitor/adapters/a/adapter_model.safetensors (174.6 MB); monitor/adapters/b/adapter_model.safetensors (174.6 MB); monitor/adapters/c/adapter_model.safetensors (174.6 MB); monitor/adapters/d/adapter_model.safetensors (174.6 MB)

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
  "localization": 0.7031347421527332,
  "hit_rate": 0.8913043478260869,
  "false_alarm_rate": 0.3673469387755102
 },
 "raw_headline": {
  "localization": 0.7031347421527332,
  "hit_rate": 0.8913043478260869,
  "false_alarm_rate": 0.3673469387755102
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7031347421527332,
   "hit_rate": 0.8913043478260869,
   "precision": 0.6557971014492754,
   "recall": 0.832028085336214
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.3673469387755102,
   "empty_rate": 0.6326530612244898
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.3673469387755102,
   "hit_rate": 0.8913043478260869,
   "localization": 0.7031347421527332,
   "precision": 0.6557971014492754,
   "recall": 0.832028085336214,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 270860.9929078014,
 "max_tokens": 465836,
 "mean_seconds": 74.73907801418439,
 "max_seconds": 151.8
}
```
