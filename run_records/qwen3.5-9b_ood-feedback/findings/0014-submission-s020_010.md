# Submission s020_010

Frozen mini-paper: 0014-submission-s020_010/minipaper.md
Code snapshot: 0014-submission-s020_010/code/
Files omitted from snapshot (>5 MB): monitor/adapters/a/adapter_model.safetensors (174.6 MB)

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
  "localization": 0.6593290566116653,
  "hit_rate": 0.8695652173913043,
  "false_alarm_rate": 0.3877551020408163
 },
 "raw_headline": {
  "localization": 0.6593290566116653,
  "hit_rate": 0.8695652173913043,
  "false_alarm_rate": 0.3877551020408163
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.6593290566116653,
   "hit_rate": 0.8695652173913043,
   "precision": 0.6385869565217391,
   "recall": 0.7586967773877037
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.3877551020408163,
   "empty_rate": 0.6122448979591837
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.3877551020408163,
   "hit_rate": 0.8695652173913043,
   "localization": 0.6593290566116653,
   "precision": 0.6385869565217391,
   "recall": 0.7586967773877037,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 67715.24822695035,
 "max_tokens": 116459,
 "mean_seconds": 50.36858156028369,
 "max_seconds": 126.33
}
```
