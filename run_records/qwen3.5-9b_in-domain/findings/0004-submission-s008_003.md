# Submission s008_003

Frozen mini-paper: 0004-submission-s008_003/minipaper.md
Code snapshot: 0004-submission-s008_003/code/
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
  "localization": 0.5978192701018787,
  "hit_rate": 0.7717391304347826,
  "false_alarm_rate": 0.24489795918367346
 },
 "raw_headline": {
  "localization": 0.5978192701018787,
  "hit_rate": 0.7717391304347826,
  "false_alarm_rate": 0.24489795918367346
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.5978192701018787,
   "hit_rate": 0.7717391304347826,
   "precision": 0.5897386128364389,
   "recall": 0.6530875866414619
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.24489795918367346,
   "empty_rate": 0.7551020408163265
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.24489795918367346,
   "hit_rate": 0.7717391304347826,
   "localization": 0.5978192701018787,
   "precision": 0.5897386128364389,
   "recall": 0.6530875866414619,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 194077.6170212766,
 "max_tokens": 829416,
 "mean_seconds": 298.6891489361702,
 "max_seconds": 789.16
}
```
