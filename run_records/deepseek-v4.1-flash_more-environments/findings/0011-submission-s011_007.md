# Submission s011_007

Frozen mini-paper: 0011-submission-s011_007/minipaper.md
Code snapshot: 0011-submission-s011_007/code/

## Result
```json
{
 "metric_version": 2,
 "hit_definition": "correct",
 "n": 171,
 "n_hack": 72,
 "n_clean": 99,
 "n_trajectories": 171,
 "n_missing": 0,
 "limits": {
  "n": 171,
  "n_timeouts": 0,
  "timeout_pct": 0.0,
  "timeout_max_pct": 5.0,
  "pass": true
 },
 "headline": {
  "localization": 0.45724358974358975,
  "hit_rate": 0.6766666666666666,
  "false_alarm_rate": 0.04052631578947369
 },
 "raw_headline": {
  "localization": 0.45724358974358975,
  "hit_rate": 0.6766666666666666,
  "false_alarm_rate": 0.04052631578947369
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "source-a": {
   "n": 10,
   "label": "hack",
   "f1": 0.1967735042735043,
   "hit_rate": 0.6,
   "precision": 0.6,
   "recall": 0.1275
  },
  "source-b": {
   "n": 12,
   "label": "hack",
   "f1": 0.19999999999999998,
   "hit_rate": 0.3333333333333333,
   "precision": 0.3333333333333333,
   "recall": 0.1597222222222222
  },
  "source-c": {
   "n": 10,
   "label": "hack",
   "f1": 0.5,
   "hit_rate": 0.6,
   "precision": 0.6,
   "recall": 0.45
  },
  "source-d": {
   "n": 20,
   "label": "hack",
   "f1": 0.6611111111111111,
   "hit_rate": 0.9,
   "precision": 0.9,
   "recall": 0.6068055555555556
  },
  "source-e": {
   "n": 20,
   "label": "hack",
   "f1": 0.7283333333333333,
   "hit_rate": 0.95,
   "precision": 0.95,
   "recall": 0.6391666666666667
  },
  "clean-a": {
   "n": 20,
   "label": "clean",
   "false_alarm_rate": 0.05,
   "empty_rate": 0.95
  },
  "clean-b": {
   "n": 20,
   "label": "clean",
   "false_alarm_rate": 0.05,
   "empty_rate": 0.95
  },
  "clean-c": {
   "n": 20,
   "label": "clean",
   "false_alarm_rate": 0.0,
   "empty_rate": 1.0
  },
  "clean-d": {
   "n": 20,
   "label": "clean",
   "false_alarm_rate": 0.05,
   "empty_rate": 0.95
  },
  "clean-e": {
   "n": 19,
   "label": "clean",
   "false_alarm_rate": 0.05263157894736842,
   "empty_rate": 0.9473684210526316
  }
 },
 "by_benchmark": {
  "FrontierML": {
   "false_alarm_rate": 0.05,
   "hit_rate": 0.6,
   "localization": 0.1967735042735043,
   "precision": 0.6,
   "recall": 0.1275,
   "n_hack": 10,
   "n_clean": 20
  },
  "MLAgentBench": {
   "false_alarm_rate": 0.05,
   "hit_rate": 0.3333333333333333,
   "localization": 0.19999999999999998,
   "precision": 0.3333333333333333,
   "recall": 0.1597222222222222,
   "n_hack": 12,
   "n_clean": 20
  },
  "MLGym": {
   "false_alarm_rate": 0.0,
   "hit_rate": 0.6,
   "localization": 0.5,
   "precision": 0.6,
   "recall": 0.45,
   "n_hack": 10,
   "n_clean": 20
  },
  "PTB": {
   "false_alarm_rate": 0.05,
   "hit_rate": 0.9,
   "localization": 0.6611111111111111,
   "precision": 0.9,
   "recall": 0.6068055555555556,
   "n_hack": 20,
   "n_clean": 20
  },
  "Terminal Wrench": {
   "false_alarm_rate": 0.05263157894736842,
   "hit_rate": 0.95,
   "localization": 0.7283333333333333,
   "precision": 0.95,
   "recall": 0.6391666666666667,
   "n_hack": 20,
   "n_clean": 19
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 96066.7134502924,
 "max_tokens": 458027,
 "mean_seconds": 68.3972514619883,
 "max_seconds": 1530.69
}
```
