# Submission s029_019

Frozen mini-paper: 0029-submission-s029_019/minipaper.md
Code snapshot: 0029-submission-s029_019/code/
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
  "localization": 0.6987869160657766,
  "hit_rate": 0.8804347826086957,
  "false_alarm_rate": 0.3469387755102041
 },
 "raw_headline": {
  "localization": 0.6987869160657766,
  "hit_rate": 0.8804347826086957,
  "false_alarm_rate": 0.3469387755102041
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.6987869160657766,
   "hit_rate": 0.8804347826086957,
   "precision": 0.6530797101449276,
   "recall": 0.8211585201188226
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
   "hit_rate": 0.8804347826086957,
   "localization": 0.6987869160657766,
   "precision": 0.6530797101449276,
   "recall": 0.8211585201188226,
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
 "mean_seconds": 78.84049645390071,
 "max_seconds": 159.52
}
```
