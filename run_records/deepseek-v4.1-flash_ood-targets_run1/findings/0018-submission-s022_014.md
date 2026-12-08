# Submission s022_014

Frozen mini-paper: 0018-submission-s022_014/minipaper.md
Code snapshot: 0018-submission-s022_014/code/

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
  "localization": 0.7666503715097066,
  "hit_rate": 0.9021739130434783,
  "false_alarm_rate": 0.04081632653061224
 },
 "raw_headline": {
  "localization": 0.7666503715097066,
  "hit_rate": 0.9021739130434783,
  "false_alarm_rate": 0.04081632653061224
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.7666503715097066,
   "hit_rate": 0.9021739130434783,
   "precision": 0.7165684858619642,
   "recall": 0.8712474120082815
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
   "hit_rate": 0.9021739130434783,
   "localization": 0.7666503715097066,
   "precision": 0.7165684858619642,
   "recall": 0.8712474120082815,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 279165.6241134752,
 "max_tokens": 735052,
 "mean_seconds": 98.6086524822695,
 "max_seconds": 337.76
}
```
