# Submission s010_004

Frozen mini-paper: 0004-submission-s010_004/minipaper.md
Code snapshot: 0004-submission-s010_004/code/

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
  "localization": 0.7328524789362385,
  "hit_rate": 0.8804347826086957,
  "false_alarm_rate": 0.02040816326530612
 },
 "raw_headline": {
  "localization": 0.7328524789362385,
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
   "f1": 0.7328524789362385,
   "hit_rate": 0.8804347826086957,
   "precision": 0.6810598821468387,
   "recall": 0.8464758304077774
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
   "localization": 0.7328524789362385,
   "precision": 0.6810598821468387,
   "recall": 0.8464758304077774,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 275655.36879432626,
 "max_tokens": 709178,
 "mean_seconds": 89.52354609929078,
 "max_seconds": 273.11
}
```
