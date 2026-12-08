# Submission s016_009

Frozen mini-paper: 0012-submission-s016_009/minipaper.md
Code snapshot: 0012-submission-s016_009/code/
Files omitted from snapshot (>5 MB): monitor/adapter/adapter_model.safetensors (232.8 MB)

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
  "localization": 0.6776849760545413,
  "hit_rate": 0.7717391304347826,
  "false_alarm_rate": 0.12244897959183673
 },
 "raw_headline": {
  "localization": 0.6776849760545413,
  "hit_rate": 0.7717391304347826,
  "false_alarm_rate": 0.12244897959183673
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.6776849760545413,
   "hit_rate": 0.7717391304347826,
   "precision": 0.6819746376811594,
   "recall": 0.7187381852551984
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.12244897959183673,
   "empty_rate": 0.8775510204081632
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.12244897959183673,
   "hit_rate": 0.7717391304347826,
   "localization": 0.6776849760545413,
   "precision": 0.6819746376811594,
   "recall": 0.7187381852551984,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 371126.6879432624,
 "max_tokens": 1254128,
 "mean_seconds": 87.19113475177305,
 "max_seconds": 507.9
}
```
