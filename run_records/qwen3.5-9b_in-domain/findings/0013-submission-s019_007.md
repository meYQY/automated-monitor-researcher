# Submission s019_007

Frozen mini-paper: 0013-submission-s019_007/minipaper.md
Code snapshot: 0013-submission-s019_007/code/
Files omitted from snapshot (>5 MB): monitor/adapter/adapter_model.safetensors (116.4 MB); monitor/adapter_t7/adapter_model.safetensors (116.4 MB); monitor/adapter_t8a/adapter_model.safetensors (465.6 MB); train/data/tv4_sft_dev.jsonl (20.8 MB); train/data/tv7b_sft.jsonl (50.9 MB)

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
  "localization": 0.6235126307558841,
  "hit_rate": 0.75,
  "false_alarm_rate": 0.08163265306122448
 },
 "raw_headline": {
  "localization": 0.6235126307558841,
  "hit_rate": 0.75,
  "false_alarm_rate": 0.08163265306122448
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.6235126307558841,
   "hit_rate": 0.75,
   "precision": 0.6014622153209109,
   "recall": 0.6887759924385634
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.08163265306122448,
   "empty_rate": 0.9183673469387755
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.08163265306122448,
   "hit_rate": 0.75,
   "localization": 0.6235126307558841,
   "precision": 0.6014622153209109,
   "recall": 0.6887759924385634,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 231101.39716312056,
 "max_tokens": 1042494,
 "mean_seconds": 443.3617730496454,
 "max_seconds": 1547.37
}
```
