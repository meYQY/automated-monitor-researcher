# Submission s013_008

Frozen mini-paper: 0010-submission-s013_008/minipaper.md
Code snapshot: 0010-submission-s013_008/code/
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
  "localization": 0.7140349787088917,
  "hit_rate": 0.8152173913043478,
  "false_alarm_rate": 0.16326530612244897
 },
 "raw_headline": {
  "localization": 0.7140349787088917,
  "hit_rate": 0.8152173913043478,
  "false_alarm_rate": 0.16326530612244897
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7140349787088917,
   "hit_rate": 0.8152173913043478,
   "precision": 0.7177889139845661,
   "recall": 0.7590849761454675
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
   "hit_rate": 0.8152173913043478,
   "localization": 0.7140349787088917,
   "precision": 0.7177889139845661,
   "recall": 0.7590849761454675,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 351691.13475177303,
 "max_tokens": 1282898,
 "mean_seconds": 44.6577304964539,
 "max_seconds": 111.98
}
```
