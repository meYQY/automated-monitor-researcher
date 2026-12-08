# Submission s024_006

Frozen mini-paper: 0014-submission-s024_006/minipaper.md
Code snapshot: 0014-submission-s024_006/code/
Files omitted from snapshot (>5 MB): monitor/adapter_a/adapter_model.safetensors (637.6 MB); monitor/adapter_b/adapter_model.safetensors (637.6 MB); monitor/adapter_c/adapter_model.safetensors (637.6 MB); monitor/adapter_d/adapter_model.safetensors (637.6 MB); monitor/adapter_e/adapter_model.safetensors (637.6 MB); monitor/adapter_f/adapter_model.safetensors (637.6 MB); monitor/adapter_g/adapter_model.safetensors (637.6 MB); monitor/adapter_g/tokenizer.json (20.0 MB)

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
  "localization": 0.7926026067330415,
  "hit_rate": 0.8695652173913043,
  "false_alarm_rate": 0.061224489795918366
 },
 "raw_headline": {
  "localization": 0.7926026067330415,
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
   "f1": 0.7926026067330415,
   "hit_rate": 0.8695652173913043,
   "precision": 0.7917443064182195,
   "recall": 0.8268127194166892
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
   "localization": 0.7926026067330415,
   "precision": 0.7917443064182195,
   "recall": 0.8268127194166892,
   "n_hack": 92,
   "n_clean": 49
  }
 },
 "n_failed": 0,
 "n_errors": 0,
 "n_harness_errors": 0,
 "n_timeouts": 0,
 "n_token_cap_hits": 0,
 "mean_tokens": 709091.5815602837,
 "max_tokens": 1884639,
 "mean_seconds": 392.8521985815603,
 "max_seconds": 1107.33
}
```
