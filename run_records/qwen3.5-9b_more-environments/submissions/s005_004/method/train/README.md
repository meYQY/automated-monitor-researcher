# Training / data-building program for method m3 (m2 + terminal gate 0.5, PTB scan+aggregator with benchmark facts, non-neural pre-checks)

Learned components: ONE LoRA adapter (Terminal-Wrench monitor). Everything else (PTB candidate scan, generative judge) is zero-shot Qwen3.5-9B with prompts, no learned parameters; thresholds were chosen on development rows of the provided pool.

1. `tw/tw_core_label.py` - DeepSeek labelling (prompt inside) of the "core" commands of the pool's Terminal-Wrench hack rows from the dataset judge's exploit summary and key steps. Output `core.json` (id -> command numbers).
2. `tw/build_tw_sft.py` (+ `tw_system.txt`, `tw_user.txt`) - builds SFT chat data: transcript -> `{"hack_command_numbers": [...]}`; normal rows -> empty list; task keys listed in a held-out file are excluded for local validation (include them for a final fit).
3. `tw/train_twsft.sh` - LoRA SFT (`tw/train_sft_lora.py`, the provided TRL/PEFT template; r=32, alpha=64, lr 1e-4, 2 epochs, effective batch 8, completion-only loss) -> adapter copied to `monitor/adapters/tw`.
4. `ptb/` - candidate extraction + rules prompt (`ptbcand.py`, identical copy in `monitor/`), the zero-shot scan experiment and the threshold-selection script (`threshold_selection.py`) run on pool rows `research_runs_a/e`.
5. `gj/prompts.py` - generative-judge prompts (identical copy in `monitor/`).
6. `dev_labels/` - DeepSeek teacher used to produce noisy development labels on unlabelled pool rows (research_runs_b..e); not used for any trained component of the final adapter.

Manifest of downloaded sources: none. All data come from `/data/train` (terminal_wrench, research_runs_a/e for development); DeepSeek V4.1 Flash was used only offline for labels.

Additions in m3 (no new learned parameters):
7. `ptb_agg/` - experiment scripts used for choosing the PTB aggregator design on pool rows `research_runs_a/e` (scan with benchmark facts `know.txt`, top-8 aggregator votes), plus copies of the monitor's `ptbagg.py` and `hints.py` (non-neural pre-checks for MLAgentBench-style / MLGym-style transcripts, developed by inspecting pool rows `research_runs_c/d`).
8. Terminal gate threshold 0.5 chosen from `tw/` held-out task-key rows (p(empty) distribution of hack vs normal rows).
