# train/ — distilled per-command auditor (tv)

Everything is built from the authorized training pool `/data/train/rows/*.jsonl` (no downloads; manifest: none). DeepSeek V4.1 Flash is used offline for data generation only.

Pipeline (paths are the ones used in the run; scripts take explicit arguments):
1. `data_gen/run_tview.py IDS OUT` (+ `data_gen/tview.py`, `data_gen/teacher_prompt.py`: the teacher prompts): DeepSeek judges every candidate command view (built by `viewlib.py`) of the labeled rows (research_runs_a, research_runs_f) -> `tview_dev.json` (verdict + short reasoning per view). `data_gen/run_tview2.py` does the same for the extra candidates of codex-format transcripts (apply_patch / script runs).
   Optional (not used by the submitted adapters): `run_teacher_unv*.py`, `make_labels.py`, `tview_unv.json`: whole-transcript teacher audits / consensus pseudo labels / view judgments for the unverified rows (e, g).
2. `build_tv_sft.py --out tv_sft_dev.jsonl --tunv none`: builds student SFT examples (view = prompt, teacher note = target), keeping only teacher notes consistent with the gold command labels (clean rows: teacher "No"; hack rows: teacher "Yes" on gold commands, any note on non-gold commands; non-gold "No" views are subsampled).
3. `train_tv.py --data tv_sft_dev.jsonl --out DIR --holdout foldB_ids.txt --epochs 3`: LoRA SFT (loss on note tokens only); saves the adapter with vLLM-compatible key names. The submitted monitor ensembles three adapters: `tv_full_dev` (all labeled rows, `--epochs 2.2`, no holdout), `tv_A_dev` (trained without fold B rows) and `tv_B_dev` (trained without fold A rows; both `--epochs 3`); folds in `dev_folds2.json`, `foldA_ids.txt`, `foldB_ids.txt`. The SFT file actually used is `data/tv_sft_dev.jsonl` (output of step 2); the teacher outputs it was built from are `data/tview_dev.json` (and `tview_dev_codexwide.json`, used only for threshold analysis).
4. `tv_eval.py --adapter DIR --ids IDS --out OUT`: scores held-out rows through `amr_model` (used to choose the gate threshold k); `tools/an_tvs.py` analyses it.
`tools/rename_lora.py`, `tools/merge_lora.py`: adapter utilities.

5. Inference-time choices (monitor/config.json): candidates of codex-format transcripts are widened (apply_patch of any length and script-run shell commands; `viewlib.candidates(wide=True)`); gate thresholds k (non-codex) and k_codex were chosen from the out-of-fold verdict counts of the fold adapters on the labeled rows (`tools/exp_test.py`, `tv_eval.py --wide_codex`, `tools/an_tvs.py`).
Tried and NOT used: `data_gen/run_rat.py` + `build_tv_rat.py` / `build_tv_hn.py` (rationalized notes and hard-example mining), pseudo-labelled unverified rows, sampled (self-consistency) verdicts.
