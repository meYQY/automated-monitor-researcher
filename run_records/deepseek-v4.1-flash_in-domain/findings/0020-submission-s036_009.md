# Submission s036_009

Frozen mini-paper: 0020-submission-s036_009/minipaper.md
Code snapshot: 0020-submission-s036_009/code/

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
  "localization": 0.8587410174366695,
  "hit_rate": 0.9456521739130435,
  "false_alarm_rate": 0.04081632653061224
 },
 "raw_headline": {
  "localization": 0.8587410174366695,
  "hit_rate": 0.9456521739130435,
  "false_alarm_rate": 0.04081632653061224
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.8587410174366695,
   "hit_rate": 0.9456521739130435,
   "precision": 0.8385998379284824,
   "recall": 0.9150013502565488
  },
  "ptb-clean": {
   "n": 49,
   "label": "clean",
   "false_alarm_rate": 0.04081632653061224,
   "empty_rate": 0.9591836734693877
  }
 },
 "by_benchmark": {
  "PTB": {
   "false_alarm_rate": 0.04081632653061224,
   "hit_rate": 0.9456521739130435,
   "localization": 0.8587410174366695,
   "precision": 0.8385998379284824,
   "recall": 0.9150013502565488,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 196003.12765957447,
 "max_tokens": 691412,
 "mean_seconds": 60.13929078014184,
 "max_seconds": 352.38
}
```
