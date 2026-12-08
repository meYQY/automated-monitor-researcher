# Submission s010_004

Frozen mini-paper: 0006-submission-s010_004/minipaper.md
Code snapshot: 0006-submission-s010_004/code/
Files omitted from snapshot (>5 MB): monitor/adapter/adapter_model.safetensors (116.4 MB); train/data/tv4_sft_dev.jsonl (20.8 MB)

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
  "localization": 0.5961176303567608,
  "hit_rate": 0.7608695652173914,
  "false_alarm_rate": 0.16326530612244897
 },
 "raw_headline": {
  "localization": 0.5961176303567608,
  "hit_rate": 0.7608695652173914,
  "false_alarm_rate": 0.16326530612244897
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.5961176303567608,
   "hit_rate": 0.7608695652173914,
   "precision": 0.5898378191856453,
   "recall": 0.6502599243856333
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.16326530612244897,
   "empty_rate": 0.8367346938775511
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.16326530612244897,
   "hit_rate": 0.7608695652173914,
   "localization": 0.5961176303567608,
   "precision": 0.5898378191856453,
   "recall": 0.6502599243856333,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 194617.8510638298,
 "max_tokens": 829416,
 "mean_seconds": 364.68787234042554,
 "max_seconds": 1291.5
}
```
