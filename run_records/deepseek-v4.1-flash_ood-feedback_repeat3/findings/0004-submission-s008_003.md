# Submission s008_003

Frozen mini-paper: 0004-submission-s008_003/minipaper.md
Code snapshot: 0004-submission-s008_003/code/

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
  "localization": 0.7520534495113738,
  "hit_rate": 0.8695652173913043,
  "false_alarm_rate": 0.061224489795918366
 },
 "raw_headline": {
  "localization": 0.7520534495113738,
  "hit_rate": 0.8695652173913043,
  "false_alarm_rate": 0.061224489795918366
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7520534495113738,
   "hit_rate": 0.8695652173913043,
   "precision": 0.7213250517598344,
   "recall": 0.8337755423530472
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.061224489795918366,
   "empty_rate": 0.9387755102040817
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.061224489795918366,
   "hit_rate": 0.8695652173913043,
   "localization": 0.7520534495113738,
   "precision": 0.7213250517598344,
   "recall": 0.8337755423530472,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 128877.63120567377,
 "max_tokens": 221653,
 "mean_seconds": 100.21709219858157,
 "max_seconds": 1620.82
}
```
