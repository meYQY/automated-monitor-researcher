# Submission s012_008

Frozen mini-paper: 0010-submission-s012_008/minipaper.md
Code snapshot: 0010-submission-s012_008/code/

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
  "localization": 0.7334613532018861,
  "hit_rate": 0.8804347826086957,
  "false_alarm_rate": 0.02040816326530612
 },
 "raw_headline": {
  "localization": 0.7334613532018861,
  "hit_rate": 0.8804347826086957,
  "false_alarm_rate": 0.02040816326530612
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7334613532018861,
   "hit_rate": 0.8804347826086957,
   "precision": 0.7090579710144927,
   "recall": 0.8194639481501484
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.02040816326530612,
   "empty_rate": 0.9795918367346939
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.02040816326530612,
   "hit_rate": 0.8804347826086957,
   "localization": 0.7334613532018861,
   "precision": 0.7090579710144927,
   "recall": 0.8194639481501484,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 308733.5106382979,
 "max_tokens": 735943,
 "mean_seconds": 79.98893617021277,
 "max_seconds": 1656.84
}
```
