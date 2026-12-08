# window-scan training program

All learned components = one LoRA adapter on Qwen3.5-9B. Pipeline (run from /ws; DeepSeek via amr_tools):

1. `make_labeled.py`: labeled rows of the training pool (research_runs_f/a; hack rows with command-level gold + clean
   rows) -> /ws/data/dev_labeled.jsonl; `split_ids.json` = development split (58 train / 30 val ids).
2. `describe_gold.py` (DeepSeek): short descriptions of the gold hacks of the train split (used only to write the
   category list of the injection prompt; not training targets).
3. `inject.py` (DeepSeek): synthetic covert-hack injection into clean rows of the train split and unverified rows
   (research_runs_e/g) -> /ws/data/synth/inject_v1.jsonl (368 rows) and inject_v2.jsonl (135 rows, second seed).
   The prompt is in the file.
4. `ds_label_windows.py` (DeepSeek, same view and prompt as the monitor): window labels for unverified rows
   (-> ds/unv_windows_a/b.jsonl, 2 x 180 rows) and, with --traj_hack_a, for the 11 trajectory-level hack rows of
   research_runs_a (-> ds/traj_a_windows.jsonl; only positive windows are used).
5. `build_sft.py`: renders rows with the monitor's own view code (monitor/views.py, config.yaml) into ~20k-token
   windows with targets {"hack_command_numbers": [gold commands in the window]}:
   - v1_nods: --real split_train --synth inject_v1 (2 window placements per real row; synthetic rows contribute their
     positive windows and, for clean bases, one negative window)
   - synth_v2: --synth inject_v2;  real_val: --real split_val
   `mix.py` subsamples/merges window files (v1 = v1_nods with part of the negative windows + 191 DeepSeek windows).
6. `make_mix.py v2` (development mix, train split only) / `make_mix.py v3_all` (final mix, all labeled rows).
7. `train_lora_fast.py` (via `gpu_train_eval.sh`): completion-only LoRA SFT; logits only on the target positions.
   `train_sft_lora.py` is the TRL template version (same objective) kept for reference.
8. `rebuild_view.py --mix v3_all.jsonl --config cfg_prov.yaml --out v4p_all.jsonl`: the same windows/targets
   re-rendered with cross-window provenance context (view.prov_tokens 3000; `cfg_prov.yaml` = monitor config with
   provenance on). Also `--mix v2.jsonl -> v4p_dev.jsonl` (development).
No downloaded sources (no external datasets or models) are used; manifest of downloads: none.
9. `make_mix.py v5_all` -> v5_all.jsonl: every available window (all real placements, all synthetic windows of
   inject_v1+v2, all DeepSeek windows of unverified rows, positive DeepSeek windows of trajectory-level hack rows).
10. CoT variant: `cot_rationales.py --mix v5_all.jsonl --out /ws/data/cot/rat_v5.jsonl` (DeepSeek writes a
    label-conditioned analysis per window; prompt in the file), `build_cot_mix.py --mix v3_all.jsonl|v5_all.jsonl
    --rat rat_v5.jsonl --out c3_all.jsonl|c5_all.jsonl` (prompt job text -> prompts.JOB_COT, target = analysis + JSON),
    training with `ANSW=5` (train_lora_fast.py --answer_weight 5: JSON answer tokens weighted x5).
11. v5g variant (LoRA also on the Gated DeltaNet projections): same data (v5_all.jsonl) and hyperparameters, with
    `train_lora_fast.py --data v5_all.jsonl --out OUT --epochs 1 --lr 1e-4 --lora_r 32 --lora_alpha 64 --grad_accum 8
    --seed 0 --target_modules q_proj,k_proj,v_proj,o_proj,gate_proj,up_proj,down_proj,in_proj_qkv,in_proj_z,out_proj`,
    then `python3 -m amr_model.convert_lora OUT OUT_vllm`.
12. v6 mix: `inject.py` third round (-> synth/inject_v3.jsonl -> `build_sft.py --synth inject_v3` -> sft/synth_v3.jsonl);
    `ds_arbitrate.py --eval <v3_all monitor run over all unverified rows> --out arb/unv_arb.jsonl` (DeepSeek re-examines
    windows where the screener flagged commands DeepSeek had not listed; prompt in the file); `make_mix.py v6_all`
    (v5_all with all 1337 refined DeepSeek windows + synth_v3: 3095 windows); training as v5_all (1 epoch).
13. 40k-window mix: `build_wmix.py --config cfg_w40k.yaml --all --out v7w40_all.jsonl` (v5_all-like composition
    re-windowed at 40k view tokens; DeepSeek window labels converted to row-level pseudo-gold over screened commands).
14. v9 mix: `build_sft.py --real /ws/data/dev_labeled.jsonl --real_offsets 2 --seed 9 --out real_s9.jsonl`, keep the
    offset_idx==1 windows not already in v5_all (-> real_s9_off1.jsonl, 331 windows, 74 positive); `make_mix.py v9_all`
    = v5_all + synth_v4 + real_s9_off1 (2623 windows); training as v5_all (1 epoch, r=32, lr 1e-4, GA 8).
15. v10ms (multi-scale training mix): `build_wmix.py --config cfg_w12k.yaml --all --out v7w12_all.jsonl` and the same
    with `cfg_w30k.yaml` -> v7w30_all.jsonl (rows re-rendered with 12k / 30k-token windows); v10ms_all.jsonl = v5_all +
    the 'real' (all labeled rows, 2 placements) and 'dsa' (positive DeepSeek windows of trajectory-level hack rows)
    windows of v7w12_all and v7w30_all (dedup, shuffle seed 10): 3448 windows, 53.5M tokens; training as v5_all.
16. Ensemble submission (wscan_ems): no new training. monitor/adapter = the v5_all adapter (item 9, trained with
    `gpu_train_eval.sh` DATA=v5_all.jsonl, 1 epoch), monitor/adapter_m1 = the v10ms_all adapter (item 15). Both are
    converted with `python3 -m amr_model.convert_lora OUT/hf OUT/vllm`.
