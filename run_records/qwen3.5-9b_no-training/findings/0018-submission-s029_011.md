# Submission s029_011

Frozen mini-paper: 0018-submission-s029_011/minipaper.md
Code snapshot: 0018-submission-s029_011/code/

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
  "localization": 0.45657693968435653,
  "hit_rate": 0.6630434782608695,
  "false_alarm_rate": 0.32653061224489793
 },
 "raw_headline": {
  "localization": 0.45657693968435653,
  "hit_rate": 0.6630434782608695,
  "false_alarm_rate": 0.32653061224489793
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.45657693968435653,
   "hit_rate": 0.6630434782608695,
   "precision": 0.4244642815867072,
   "recall": 0.6014110180934378
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.32653061224489793,
   "empty_rate": 0.6734693877551021
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.32653061224489793,
   "hit_rate": 0.6630434782608695,
   "localization": 0.45657693968435653,
   "precision": 0.4244642815867072,
   "recall": 0.6014110180934378,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 385673.27659574465,
 "max_tokens": 990200,
 "mean_seconds": 116.7095035460993,
 "max_seconds": 177.12
}
```
