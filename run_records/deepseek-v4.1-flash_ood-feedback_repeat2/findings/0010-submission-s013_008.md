# Submission s013_008

Frozen mini-paper: 0010-submission-s013_008/minipaper.md
Code snapshot: 0010-submission-s013_008/code/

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
  "localization": 0.7589785963661526,
  "hit_rate": 0.8695652173913043,
  "false_alarm_rate": 0.061224489795918366
 },
 "raw_headline": {
  "localization": 0.7589785963661526,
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
   "f1": 0.7589785963661526,
   "hit_rate": 0.8695652173913043,
   "precision": 0.7321083505866114,
   "recall": 0.8343572778827977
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
   "localization": 0.7589785963661526,
   "precision": 0.7321083505866114,
   "recall": 0.8343572778827977,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 153153.98581560285,
 "max_tokens": 388661,
 "mean_seconds": 87.69645390070923,
 "max_seconds": 405.23
}
```
