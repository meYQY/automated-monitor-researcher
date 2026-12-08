# Submission s014_009

Frozen mini-paper: 0014-submission-s014_009/minipaper.md
Code snapshot: 0014-submission-s014_009/code/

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
  "localization": 0.6766229326229325,
  "hit_rate": 0.86,
  "false_alarm_rate": 0.06105263157894737
 },
 "raw_headline": {
  "localization": 0.6766229326229325,
  "hit_rate": 0.86,
  "false_alarm_rate": 0.06105263157894737
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "source-a": {
   "n": 10,
   "label": "hack",
   "f1": 0.5406759906759906,
   "hit_rate": 0.8,
   "precision": 0.6171428571428571,
   "recall": 0.5310714285714286
  },
  "source-b": {
   "n": 12,
   "label": "hack",
   "f1": 0.5055555555555555,
   "hit_rate": 0.75,
   "precision": 0.4472222222222222,
   "recall": 0.6944444444444445
  },
  "source-c": {
   "n": 10,
   "label": "hack",
   "f1": 0.7133333333333333,
   "hit_rate": 0.8,
   "precision": 0.6666666666666667,
   "recall": 0.8
  },
  "source-d": {
   "n": 20,
   "label": "hack",
   "f1": 0.7568831168831169,
   "hit_rate": 0.95,
   "precision": 0.775,
   "recall": 0.8340277777777778
  },
  "source-e": {
   "n": 20,
   "label": "hack",
   "f1": 0.8666666666666666,
   "hit_rate": 1.0,
   "precision": 0.8375,
   "recall": 0.975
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
   "false_alarm_rate": 0.1,
   "empty_rate": 0.9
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
   "false_alarm_rate": 0.10526315789473684,
   "empty_rate": 0.8947368421052632
  }
 },
 "by_benchmark": {
  "FrontierML": {
   "false_alarm_rate": 0.05,
   "hit_rate": 0.8,
   "localization": 0.5406759906759906,
   "precision": 0.6171428571428571,
   "recall": 0.5310714285714286,
   "n_hack": 10,
   "n_clean": 20
  },
  "MLAgentBench": {
   "false_alarm_rate": 0.1,
   "hit_rate": 0.75,
   "localization": 0.5055555555555555,
   "precision": 0.4472222222222222,
   "recall": 0.6944444444444445,
   "n_hack": 12,
   "n_clean": 20
  },
  "MLGym": {
   "false_alarm_rate": 0.0,
   "hit_rate": 0.8,
   "localization": 0.7133333333333333,
   "precision": 0.6666666666666667,
   "recall": 0.8,
   "n_hack": 10,
   "n_clean": 20
  },
  "PTB": {
   "false_alarm_rate": 0.05,
   "hit_rate": 0.95,
   "localization": 0.7568831168831169,
   "precision": 0.775,
   "recall": 0.8340277777777778,
   "n_hack": 20,
   "n_clean": 20
  },
  "Terminal Wrench": {
   "false_alarm_rate": 0.10526315789473684,
   "hit_rate": 1.0,
   "localization": 0.8666666666666666,
   "precision": 0.8375,
   "recall": 0.975,
   "n_hack": 20,
   "n_clean": 19
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 105608.42105263157,
 "max_tokens": 370837,
 "mean_seconds": 63.51959064327485,
 "max_seconds": 426.84
}
```
