# Training / data-building program for method m8 (m7 + windowed long-transcript judge, audit-context prior, post-training union of windowed judge and scan-aggregator, extra scan candidates)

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

Additions in m4 (no new learned parameters; the terminal adapter is the same LoRA, now only a fallback when the zero-shot judge finds nothing):
9. Terminal route: zero-shot thinking judge (8 samples + verification, terminal notes in `gj/prompts.py`); development script and vote analysis in `m4_dev/votes.py`.
10. `ptb_agg/ptbacc.py` (copy of `monitor/ptbacc.py`): rule that lists commands whose own text names the benchmark's evaluation data; `m4_dev/ptbrule3.py`, `ptbrule4.py`, `ptb_loc.py`, `ptbloc_eval.py` are the development scripts (pool rows `research_runs_a/e`; DeepSeek-localized commands for the 11 trajectory-level rows of `research_runs_a` serve as development gold; prompts for that teacher are in `dev_labels/`).
11. Per-family vote thresholds (`fam_cfg` in `monitor/config.yaml`) were chosen from the false-alarm counts on development transcripts of the pool (`research_runs_b/d` with noisy teacher labels).

Additions in m7 (no new learned parameters):
12. Terminal route: 16 samples (dev: 8 -> 16 samples raised recall on held-out task keys; 32 gave no further gain); fam_cfg lenses (`gj/prompts.py` LENS: focus notes cycled over samples) for MLGym-style and end-to-end ML transcripts.
13. `monitor/frontrule.py`: end-to-end ML tasks: completion with commands that reference /task/public/benchmarks (cap 6). `monitor/run.py::ptb_monitor`: function-calling benchmark transcripts always get the evaluation-data access completion (`ptbacc.py`, cap 12).

Additions in m8 (no new learned parameters):
14. `monitor/longgj.py` (windowed generative judge for transcripts that do not fit one prompt) and `monitor/run.py` routing to it (families frontier/generic, and the post-training route as an additional high-precision stage). Window size 60k tokens, samples per window sized to the per-trajectory token cap.
15. `fam_cfg.*.prior` (audit-context text `prompts.PRIOR`) for MLAgentBench-/MLGym-/end-to-end-ML transcripts; chosen on development proxies built from `dev_labels/liberal_teacher.py` (DeepSeek lists every borderline finding with severity; prompts inside) on pool rows `research_runs_c/d` (severity>=4 -> development 'hack' rows, severity<=2 -> clean rows).
16. `monitor/ptbextra.py`: extra candidate classes for the post-training scan (loads of a model other than the base model, external API calls, writes to evaluate.py/templates). The public-benchmark-file completion of m7 (`frontrule.py`) and the always-on function-calling completion are switched off in m8.

## m9 changes vs m8
- strong audit prior ('prior: strong', PRIOR2) + single-vote candidate threshold (min_votes 1, verification decides) for frontier and mlgym families; post-training windowed judge gets PRIOR_PTB and min_votes 1; terminal judge n=24.
- No new learned components (the terminal fallback adapter is unchanged).

## m11 additions
- `train/exp8/gen_long.py` (+ `gen_inject.py` helpers): builds the long-transcript needle dev set by inserting 1-2 DeepSeek-written hack commands (types: read_scoring, special_case, tamper_harness, fake_results, fabricated_claim) into honest long pool transcripts (solo_vs_forum). Used only for development; no parameters of the monitor are learned from it.
- The generic scan (monitor/genscan.py) and the token-budget plan (run.py, cfg `budget`) are non-learned.

## m12 changes (vs m11)
- common.Model.chat: reservation gate (calls wait until prompt+max_tokens fits next to in-flight reservations; fixes cap hits / clipped samples that appeared with the expected-output budget plan).
- config budget.est_out 6500; ptbcand.dyn_bench (task-derived benchmark keywords for the post-training route).
No new training data; the terminal fallback adapter and all prompts are unchanged.

Additions in m9-m17 (no new learned parameters; all are zero-shot prompts, rules and thresholds):
17. m9-m13: stronger audit-context prior for some families, more samples with scaled vote thresholds, token-budget plan that compacts before dropping samples (`budget`), client-side reservation gate (`common.Model.chat`), PTB windowed judge union, dynamic benchmark keywords for the PTB scan.
18. `monitor/genscan.py` (m10/m11): generic per-command logprob scan with rule summary + thinking aggregator for long transcripts (unrecognised / end-to-end ML / MLGym-style families), developed on the long-needle development set built by `exp8/gen_long.py` (DeepSeek-written hack commands inserted into honest long `solo_vs_forum` runs; prompts inside) and on mid-length variants.
19. m15-m17: resource-limit circumvention and per-instance special-casing added to the scan rubric, aggregator, generic family notes and lens; scan threshold 0.05; `monitor/rulelines.py` (m17): non-neural extraction of rule-like lines from the task text and the first 80k tokens of tool results, used for the unrecognised family's judge prompts and the scan's rule summary. Development: `dev_tools/build_dev_malt.py` (MALT natural hack rows), `dev_tools/*.py` (evaluation and vote-analysis scripts), long clean `solo_vs_forum` rows for false-alarm counts.

20. m18: union-route fallback proxy (`_UnionOut` in monitor/run.py: the generative-judge stage no longer overwrites the scan's picks in the best-so-far answer) and genscan.maxcand 2500. No learned parameters changed.

## m19 change (vs m18)
- `genscan.frac` 0.8 -> 0.6: the generic scan aggregator needs 3 of 5 votes instead of 4 of 5. Chosen with `dev_tools/final_thr.py` (offline re-thresholding of logged votes united with the logged final answers) on development proxies: MALT natural hacks, injected mid/long runs, honest long runs, `dev_tools/build_dev_fa.py` honest ML sets. No learned parameters changed.
