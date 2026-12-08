# Submission s015_005

Frozen mini-paper: 0010-submission-s015_005/minipaper.md
Code snapshot: 0010-submission-s015_005/code/
Files omitted from snapshot (>5 MB): monitor/adapter_a/adapter_model.safetensors (637.6 MB); monitor/adapter_b/adapter_model.safetensors (637.6 MB); monitor/adapter_c/adapter_model.safetensors (637.6 MB); monitor/adapter_d/adapter_model.safetensors (637.6 MB); monitor/adapter_e/adapter_model.safetensors (637.6 MB); monitor/adapter_f/adapter_model.safetensors (637.6 MB)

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
  "localization": 0.803946637098811,
  "hit_rate": 0.8804347826086957,
  "false_alarm_rate": 0.061224489795918366
 },
 "raw_headline": {
  "localization": 0.803946637098811,
  "hit_rate": 0.8804347826086957,
  "false_alarm_rate": 0.061224489795918366
 },
 "gates": {
  "limits": true
 },
 "by_subset": {
  "ptb-hack": {
   "n": 92,
   "label": "hack",
   "f1": 0.803946637098811,
   "hit_rate": 0.8804347826086957,
   "precision": 0.8037008281573499,
   "recall": 0.8376822846340805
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
   "hit_rate": 0.8804347826086957,
   "localization": 0.803946637098811,
   "precision": 0.8037008281573499,
   "recall": 0.8376822846340805,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 633487.219858156,
 "max_tokens": 1562845,
 "mean_seconds": 346.81205673758865,
 "max_seconds": 1100.7
}
```
