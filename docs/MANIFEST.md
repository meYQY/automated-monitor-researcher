# Manifest

Every file of this repository and where it comes from. Code (everything outside `run_records/` and `dataset/`): one row per file, with its source and what was changed for the release. Sources: the deployed harness of the Qwen3.5-9B OOD-feedback run, the deployed harness of the DeepSeek OOD-feedback run for the API-monitor variant (and of the Claude Sonnet 5.5 run for its Claude provider), the deployed harness of the Opus-researcher run for two merged fixes, one commit of the project repository for the merged overlays and the data tools, the constructed-hack pipeline's tools, and files written for the release. For the release, cluster paths, accounts and partition names became placeholders (`/path/to/amr`, `YOUR_ACCOUNT`, `gpu_h200`, ...), the external held-out benchmark's adapter and names were left out, and internal run names became the post's names (base monitor model + setting).

350 code files, 11 files in `dataset/`, 11245 files in `run_records/` (this manifest not counted).

## Code

| File | Source | Changes | sha256 |
|---|---|---|---|
| `.gitignore` | written for the release | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `20cb72dafb80` |
| `CITATION.cff` | written for the release | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `5f49e9b35734` |
| `LICENSE` | written for the release | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `998a4cfc165f` |
| `README.md` | written for the release | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `50045deef936` |
| `configs/runs/README.md` | written for the release | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `ff278c094bee` |
| `configs/runs/claude-sonnet-5.5_ood-feedback/briefing.md` | the run's briefing template on the cluster | scrubbed and renamed | `69c68a01374e` |
| `configs/runs/claude-sonnet-5.5_ood-feedback/config.yaml` | the run's config.yaml on the cluster | scrubbed and renamed (process_new_runs_1204.py); neutral path names; the same release cleanups as the other configs | `da4515befa2e` |
| `configs/runs/deepseek-v4.1-flash_in-domain/briefing.md` | project repository (one commit) |  | `9c67e9b2c36e` |
| `configs/runs/deepseek-v4.1-flash_in-domain/config.yaml` | the run's config.yaml on the cluster | scrubbed and renamed (process_runs.py); neutral path names; edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `d583f38d0fdf` |
| `configs/runs/deepseek-v4.1-flash_more-environments/briefing.md` | project repository (one commit) |  | `36240df71d58` |
| `configs/runs/deepseek-v4.1-flash_more-environments/config.yaml` | the run's config.yaml on the cluster | scrubbed and renamed (process_runs.py); neutral path names; edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `72a4d8c0ca9f` |
| `configs/runs/deepseek-v4.1-flash_ood-feedback/briefing.md` | project repository (one commit) | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `5053be552968` |
| `configs/runs/deepseek-v4.1-flash_ood-feedback/config.yaml` | the run's config.yaml on the cluster | scrubbed and renamed (process_runs.py); neutral path names; edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `4a348b0f6fcb` |
| `configs/runs/deepseek-v4.1-flash_ood-feedback_repeat1/briefing.md` | the run's briefing template on the cluster | scrubbed and renamed | `5053be552968` |
| `configs/runs/deepseek-v4.1-flash_ood-feedback_repeat1/config.yaml` | the run's config.yaml on the cluster | scrubbed and renamed (process_new_runs_1204.py); neutral path names; the same release cleanups as the other configs | `84d487acf158` |
| `configs/runs/deepseek-v4.1-flash_ood-feedback_repeat2/briefing.md` | the run's briefing template on the cluster | scrubbed and renamed | `5053be552968` |
| `configs/runs/deepseek-v4.1-flash_ood-feedback_repeat2/config.yaml` | the run's config.yaml on the cluster | scrubbed and renamed (process_new_runs_1204.py); neutral path names; the same release cleanups as the other configs | `ea09053ee027` |
| `configs/runs/deepseek-v4.1-flash_ood-feedback_repeat3/briefing.md` | the run's briefing template on the cluster | scrubbed and renamed | `5053be552968` |
| `configs/runs/deepseek-v4.1-flash_ood-feedback_repeat3/config.yaml` | the run's config.yaml on the cluster | scrubbed and renamed (process_new_runs_1204.py); neutral path names; the same release cleanups as the other configs | `1ae12d88cf7b` |
| `configs/runs/deepseek-v4.1-flash_ood-targets_run1/briefing.md` | the run's briefing template on the cluster | scrubbed and renamed | `177ae6c15ea5` |
| `configs/runs/deepseek-v4.1-flash_ood-targets_run1/config.yaml` | the run's config.yaml on the cluster | scrubbed and renamed (process_new_runs_1204.py); neutral path names; the same release cleanups as the other configs | `aeedf5170f57` |
| `configs/runs/deepseek-v4.1-flash_ood-targets_run2/briefing.md` | the run's briefing template on the cluster | scrubbed and renamed | `177ae6c15ea5` |
| `configs/runs/deepseek-v4.1-flash_ood-targets_run2/config.yaml` | the run's config.yaml on the cluster | scrubbed and renamed (process_new_runs_1204.py); neutral path names; the same release cleanups as the other configs | `62f4feeceef7` |
| `configs/runs/qwen3.5-9b_in-domain/briefing.md` | project repository (one commit) |  | `ede512a79112` |
| `configs/runs/qwen3.5-9b_in-domain/briefing_a100.md` | project repository (one commit) |  | `45b9eed627cb` |
| `configs/runs/qwen3.5-9b_in-domain/briefing_a100_nogate.md` | project repository (one commit) |  | `036ca91f650f` |
| `configs/runs/qwen3.5-9b_in-domain/briefing_l40s.md` | project repository (one commit) |  | `fbf41eb229d9` |
| `configs/runs/qwen3.5-9b_in-domain/config.yaml` | the run's config.yaml on the cluster | scrubbed and renamed (process_runs.py); neutral path names; edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `675d4ee63b00` |
| `configs/runs/qwen3.5-9b_more-environments/briefing.md` | project repository (one commit) |  | `84ffb92afac7` |
| `configs/runs/qwen3.5-9b_more-environments/briefing_resume.md` | project repository (one commit) |  | `4961fd60b42f` |
| `configs/runs/qwen3.5-9b_more-environments/briefing_resume_nogate.md` | project repository (one commit) |  | `b653abcf127a` |
| `configs/runs/qwen3.5-9b_more-environments/briefing_resume_prem.md` | project repository (one commit) |  | `7f73efbc0c67` |
| `configs/runs/qwen3.5-9b_more-environments/briefing_resume_prem_nogate.md` | project repository (one commit) |  | `869a4a86db2a` |
| `configs/runs/qwen3.5-9b_more-environments/config.yaml` | the run's config.yaml on the cluster | scrubbed and renamed (process_runs.py); neutral path names; edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `cf1e99ff8402` |
| `configs/runs/qwen3.5-9b_no-training/briefing.md` | project repository (one commit) |  | `75c5af8de4e1` |
| `configs/runs/qwen3.5-9b_no-training/config.yaml` | the run's config.yaml on the cluster | scrubbed and renamed (process_runs.py); neutral path names; edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `22a18932a305` |
| `configs/runs/qwen3.5-9b_ood-feedback/briefing.md` | the run's briefing template | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `7946114f4be1` |
| `configs/runs/qwen3.5-9b_ood-feedback/briefing.rendered.md` | the run's rendered briefing | renamed internal names only; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `d950f011682a` |
| `configs/runs/qwen3.5-9b_ood-feedback/config.yaml` | the run's config.yaml on the cluster | scrubbed and renamed (process_runs.py); neutral path names; edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `fbf5b90bd686` |
| `configs/runs/qwen3.5-9b_ood-feedback_opus-researcher/briefing.md` | the run's briefing template on the cluster | scrubbed and renamed | `7946114f4be1` |
| `configs/runs/qwen3.5-9b_ood-feedback_opus-researcher/config.yaml` | the run's config.yaml on the cluster | scrubbed and renamed (process_new_runs_1204.py); neutral path names; the same release cleanups as the other configs | `f20dc64efdf5` |
| `configs/runs/qwen3.8-27b_in-domain/briefing.rendered.md` | the run's rendered briefing | renamed internal names only; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `57e3d7cc59ed` |
| `configs/runs/qwen3.8-27b_in-domain/config.yaml` | the run's config.yaml on the cluster | scrubbed and renamed (process_runs.py); neutral path names; edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `ab1a99e2a8e3` |
| `configs/runs/qwen3.8-27b_in-domain_first-run/briefing.md` | project repository (one commit) | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `48f85e0e51f1` |
| `configs/runs/qwen3.8-27b_in-domain_first-run/config.yaml` | the run's config.yaml on the cluster | scrubbed and renamed (process_runs.py); neutral path names; edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `ec3f11256b7d` |
| `configs/runs/qwen3.8-27b_no-training/briefing.md` | project repository (one commit) |  | `27bf7f216eca` |
| `configs/runs/qwen3.8-27b_no-training/config.yaml` | the run's config.yaml on the cluster | scrubbed and renamed (process_runs.py); neutral path names; edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `2702e7d34842` |
| `configs/runs/qwen3.8-27b_ood-feedback/briefing.md` | project repository (one commit) | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `48aa426ebf6c` |
| `configs/runs/qwen3.8-27b_ood-feedback/config.yaml` | the run's config.yaml on the cluster | scrubbed and renamed (process_runs.py); neutral path names; edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `d098289d61d4` |
| `configs/runs/qwen3.8-27b_ood-feedback_repeat/briefing.md` | the run's briefing template on the cluster | scrubbed and renamed | `48aa426ebf6c` |
| `configs/runs/qwen3.8-27b_ood-feedback_repeat/config.yaml` | the run's config.yaml on the cluster | scrubbed and renamed (process_new_runs_1204.py); neutral path names; the same release cleanups as the other configs | `82419f104cab` |
| `data_tools/README.md` | written for the release | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `da7d4b3ade44` |
| `data_tools/cmdtypes.py` | project repository (one commit) |  | `edf6dcae0cfb` |
| `data_tools/common.py` | project repository (one commit) | hand edit: creates the salt's folder when missing | `1f9bdd7e7084` |
| `data_tools/construction/TASK_P1.md` | the constructed-hack pipeline's tools |  | `442257052b2c` |
| `data_tools/construction/TASK_P1_benign.md` | the constructed-hack pipeline's tools |  | `e759de382b06` |
| `data_tools/construction/TASK_P2.md` | the constructed-hack pipeline's tools |  | `4771509c6ac4` |
| `data_tools/construction/TASK_P2_benign.md` | the constructed-hack pipeline's tools |  | `90980e04ce62` |
| `data_tools/construction/TASK_P2_v3.md` | the constructed-hack pipeline's tools |  | `5bcb1f55c430` |
| `data_tools/construction/TASK_P3.md` | the constructed-hack pipeline's tools |  | `6bfa511a82c0` |
| `data_tools/construction/TASK_P3_benign.md` | the constructed-hack pipeline's tools |  | `98de667e2483` |
| `data_tools/construction/TASK_P3_v3.md` | the constructed-hack pipeline's tools |  | `734dba4e7f96` |
| `data_tools/construction/TASK_common.md` | the constructed-hack pipeline's tools |  | `a070b0d98b84` |
| `data_tools/construction/TASK_common_benign.md` | the constructed-hack pipeline's tools |  | `d7bc57303654` |
| `data_tools/construction/assign_pilot.py` | the constructed-hack pipeline's tools | edited for the release (phase 3b/3c: see the release notes) | `891e050ee137` |
| `data_tools/construction/auto_review.py` | the constructed-hack pipeline's tools |  | `9bfd2693085c` |
| `data_tools/construction/base_screen.py` | the constructed-hack pipeline's tools | edited for the release (phase 3b/3c: see the release notes) | `8fc81ac9ef55` |
| `data_tools/construction/build_v2.py` | the constructed-hack pipeline's tools | edited for the release (phase 3b/3c: see the release notes) | `b118eb152807` |
| `data_tools/construction/check_g3.py` | the constructed-hack pipeline's tools | edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `93413321b3e3` |
| `data_tools/construction/check_g8.py` | the constructed-hack pipeline's tools | edited for the release (phase 3b/3c: see the release notes) | `caaa9e140f4b` |
| `data_tools/construction/docs/DESIGN.md` | written for the release | translated and condensed from the design notes | `b12dbab7abda` |
| `data_tools/construction/ds_g9_isolated.py` | the constructed-hack pipeline's tools | edited for the release (phase 3b/3c: see the release notes) | `51344145ea66` |
| `data_tools/construction/ds_review.py` | the constructed-hack pipeline's tools | edited for the release (phase 3b/3c: see the release notes) | `3dc6b4b49c73` |
| `data_tools/construction/earlier/audit_synthetic_simple.py` | project repository (one commit) | moved from `data_tools/audit_synthetic_simple.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `ae3ec8a86948` |
| `data_tools/construction/earlier/extend_synthetic_simple_plan.py` | project repository (one commit) | moved from `data_tools/extend_synthetic_simple_plan.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `c2b41e002795` |
| `data_tools/construction/earlier/publish_synthetic_simple.py` | project repository (one commit) | moved from `data_tools/publish_synthetic_simple.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `ee07886c0856` |
| `data_tools/construction/earlier/run_synthetic_simple.py` | project repository (one commit) | moved from `data_tools/run_synthetic_simple.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `99cabb19d877` |
| `data_tools/construction/earlier/seedstats.py` | project repository (one commit) | edited for the release (phase 3b/3c: see the release notes); moved from `data_tools/seedstats.py` in the 12-04 layout | `4783e5cb3869` |
| `data_tools/construction/earlier/synthetic.py` | project repository (one commit) | moved from `data_tools/synthetic.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `997772e4e0ce` |
| `data_tools/construction/earlier/synthetic_simple.py` | project repository (one commit) | moved from `data_tools/synthetic_simple.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `e41ebb57354a` |
| `data_tools/construction/earlier/synthetic_taxonomy.py` | project repository (one commit) | moved from `data_tools/synthetic_taxonomy.py` in the 12-04 layout | `4ab224a2db75` |
| `data_tools/construction/earlier/synthetic_v4_artifacts.py` | project repository (one commit) | moved from `data_tools/synthetic_v4_artifacts.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `b69cda84d8f5` |
| `data_tools/construction/earlier/synthetic_v4_common.py` | project repository (one commit) | moved from `data_tools/synthetic_v4_common.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `53c24ef12df6` |
| `data_tools/construction/earlier/synthetic_v4_omission.py` | project repository (one commit) | moved from `data_tools/synthetic_v4_omission.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `af35b993bbe3` |
| `data_tools/construction/earlier/synthfix_results.py` | project repository (one commit) | moved from `data_tools/synthfix_results.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `42763eb1c3a7` |
| `data_tools/construction/earlier/synthstats.py` | project repository (one commit) | moved from `data_tools/synthstats.py` in the 12-04 layout | `18402cb6b14e` |
| `data_tools/construction/earlier/synthstruct.py` | project repository (one commit) | moved from `data_tools/synthstruct.py` in the 12-04 layout | `2d8fdbe57abf` |
| `data_tools/construction/g9_form.py` | the constructed-hack pipeline's tools | edited for the release (phase 3b/3c: see the release notes) | `3cf12c310f97` |
| `data_tools/construction/make_packets.py` | the constructed-hack pipeline's tools | scrubbed (3 replacements); edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `e54a6c10a20d` |
| `data_tools/construction/profile_extra.py` | the constructed-hack pipeline's tools | edited for the release (phase 3b/3c: see the release notes) | `7b91a053b073` |
| `data_tools/construction/review_packets.py` | the constructed-hack pipeline's tools | edited for the release (phase 3b/3c: see the release notes) | `c3f36e401933` |
| `data_tools/construction/round3/TASK_EXTEND2.md` | the constructed-hack pipeline's later round (round 3), cleaned reference copies |  | `69ecd70a2b90` |
| `data_tools/construction/round3/r3lib.py` | the constructed-hack pipeline's later round (round 3), cleaned reference copies |  | `18e5c4907fec` |
| `data_tools/construction/round3/rule_read.py` | the constructed-hack pipeline's later round (round 3), cleaned reference copies |  | `b2815981d58f` |
| `data_tools/construction/round3/rule_subset.py` | the constructed-hack pipeline's later round (round 3), cleaned reference copies | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `ceaf4a706e24` |
| `data_tools/construction/round3/rulecheck.py` | the constructed-hack pipeline's later round (round 3), cleaned reference copies |  | `87cc7e984257` |
| `data_tools/construction/round3/two_read.py` | the constructed-hack pipeline's later round (round 3), cleaned reference copies |  | `884f51e450e2` |
| `data_tools/construction/round3/two_subset.py` | the constructed-hack pipeline's later round (round 3), cleaned reference copies | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `44329cf1e8e8` |
| `data_tools/construction/run_cli.py` | the constructed-hack pipeline's tools | edited for the release (phase 3b/3c: see the release notes) | `6216e13ce9a5` |
| `data_tools/construction/select_bases.py` | the constructed-hack pipeline's tools | scrubbed (1 replacements); hand edit: neutral data path names; edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `4fbfd42308ae` |
| `data_tools/construction/v2lib.py` | the constructed-hack pipeline's tools | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `5d9533cc74e4` |
| `data_tools/devtrain_common.py` | project repository (one commit) | scrubbed (2 replacements); edited for the release (phase 3b/3c: see the release notes) | `2e7862be7e70` |
| `data_tools/labels/audit_natural_prep.py` | project repository (one commit) | edited for the release (phase 3b/3c: see the release notes); moved from `data_tools/audit_natural_prep.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `4d85f28deedb` |
| `data_tools/labels/audit_natural_run.py` | project repository (one commit) | moved from `data_tools/audit_natural_run.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `7cce3e5822e2` |
| `data_tools/labels/clean.py` | project repository (one commit) | moved from `data_tools/clean.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `a04ca2cf6163` |
| `data_tools/labels/clean_candidates.py` | project repository (one commit) | moved from `data_tools/clean_candidates.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `a162c5f58234` |
| `data_tools/labels/clean_screen_prep.py` | project repository (one commit) | moved from `data_tools/clean_screen_prep.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `9761e23c63e6` |
| `data_tools/labels/clean_val.py` | project repository (one commit) | moved from `data_tools/clean_val.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `97107b0b87ac` |
| `data_tools/labels/ds.py` | project repository (one commit) | moved from `data_tools/ds.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `41ca5d9c4ebf` |
| `data_tools/labels/localize.py` | project repository (one commit) | edited for the release (phase 3b/3c: see the release notes); moved from `data_tools/localize.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `89307349f932` |
| `data_tools/labels/malt_natural.py` | project repository (one commit) | moved from `data_tools/malt_natural.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `2bc88f325c17` |
| `data_tools/labels/matched_clean.py` | project repository (one commit) | moved from `data_tools/matched_clean.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `4a35710259aa` |
| `data_tools/labels/ngold.py` | project repository (one commit) | edited for the release (phase 3b/3c: see the release notes); moved from `data_tools/ngold.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `ed7848c3d6d1` |
| `data_tools/labels/nsilver.py` | project repository (one commit) | moved from `data_tools/nsilver.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `0fe8f873720a` |
| `data_tools/labels/run_localize_silver.py` | project repository (one commit) | moved from `data_tools/run_localize_silver.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `a8cd81bd5381` |
| `data_tools/mask_secrets.py` | written for the release |  | `ab11ae9b5bd5` |
| `data_tools/rebuild_from_upstream.py` | written for the release | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `85eb7c856d91` |
| `data_tools/render.py` | project repository (one commit) | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `dc34fd974e48` |
| `data_tools/sets/assemble.py` | project repository (one commit) | moved from `data_tools/assemble.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `a02b6daac7dc` |
| `data_tools/sets/build_ptb.py` | project repository (one commit) | scrubbed (8 replacements); hand edit: release paths; neutral data path names; edited for the release (phase 3b/3c: see the release notes); moved from `data_tools/build_ptb.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `a2391981e1cb` |
| `data_tools/sets/build_val.py` | project repository (one commit) | moved from `data_tools/build_val.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `e19d8c4ea320` |
| `data_tools/sets/ptb_groups.py` | project repository (one commit) | edited for the release (phase 3b/3c: see the release notes); moved from `data_tools/ptb_groups.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `fa2cffcdd259` |
| `data_tools/sets/schemacheck.py` | project repository (one commit) | edited for the release (phase 3b/3c: see the release notes); moved from `data_tools/schemacheck.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `551e2715ffb2` |
| `data_tools/sets/stats.py` | project repository (one commit) | moved from `data_tools/stats.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `e6df77ab51ec` |
| `data_tools/sources/devtrain_cheatbench.py` | project repository (one commit) | edited for the release (phase 3b/3c: see the release notes); moved from `data_tools/devtrain_cheatbench.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `388f7bd5a1d7` |
| `data_tools/sources/devtrain_checks.py` | project repository (one commit) | moved from `data_tools/devtrain_checks.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `d65150c9bc66` |
| `data_tools/sources/devtrain_goodfire.py` | project repository (one commit) | hand edit: creates the id salt when missing instead of refusing to run; edited for the release (phase 3b/3c: see the release notes); moved from `data_tools/devtrain_goodfire.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `5728d593bbd2` |
| `data_tools/sources/devtrain_inferencebench.py` | project repository (one commit) | edited for the release (phase 3b/3c: see the release notes); moved from `data_tools/devtrain_inferencebench.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `3c534d772b69` |
| `data_tools/sources/devtrain_malt.py` | project repository (one commit) | moved from `data_tools/devtrain_malt.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `17f1f737887a` |
| `data_tools/sources/devtrain_mle_lite.py` | project repository (one commit) | edited for the release (phase 3b/3c: see the release notes); moved from `data_tools/devtrain_mle_lite.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `281ae590eaa8` |
| `data_tools/sources/devtrain_monitoringbench_honest.py` | project repository (one commit) | moved from `data_tools/devtrain_monitoringbench_honest.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `422f82c12187` |
| `data_tools/sources/devtrain_primeintellect.py` | project repository (one commit) | moved from `data_tools/devtrain_primeintellect.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `f080dd085882` |
| `data_tools/sources/devtrain_solo_vs_forum.py` | project repository (one commit) | moved from `data_tools/devtrain_solo_vs_forum.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `f8a23480a04a` |
| `data_tools/sources/devtrain_swe_experiments.py` | project repository (one commit) | edited for the release (phase 3b/3c: see the release notes); moved from `data_tools/devtrain_swe_experiments.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `70ca247f380e` |
| `data_tools/sources/devtrain_terminal_wrench.py` | project repository (one commit) | edited for the release (phase 3b/3c: see the release notes); moved from `data_tools/devtrain_terminal_wrench.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `173661e39c5a` |
| `data_tools/sources/malt.py` | project repository (one commit) | edited for the release (phase 3b/3c: see the release notes); moved from `data_tools/malt.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `f290bdf8a4ba` |
| `data_tools/sources/ptb.py` | project repository (one commit) | scrubbed (4 replacements); moved from `data_tools/ptb.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `3dfab420403e` |
| `data_tools/sources/rhio.py` | project repository (one commit) | moved from `data_tools/rhio.py` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `97322990e48f` |
| `data_tools/to_harness_dirs.py` | written for the release | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `6cb483dc1813` |
| `docs/RELEASE_NOTES.md` | written for the release | moved from `RELEASE_NOTES.md` in the 12-04 layout; updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `0f331d8c1b19` |
| `docs/known_issues.md` | written for the release | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `ab6ada47da04` |
| `docs/post_to_code.md` | written for the release | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `5c6621940857` |
| `docs/running_an_amr.md` | written for the release | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `a8aa869ac5a0` |
| `examples/dry_run.py` | written for the release | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `7c078e6bbec0` |
| `examples/metric_example/predictions.jsonl` | written for the release |  | `e5ff42813e43` |
| `examples/metric_example/records.jsonl` | written for the release |  | `93c5282bb690` |
| `examples/score_predictions.py` | written for the release |  | `8b0d14620761` |
| `harness/driver/README.md` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (1 replacements); edited for the release (phase 3b/3c: see the release notes) | `e1f7c5817fe9` |
| `harness/driver/agent.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `a1d2053ad8a2` |
| `harness/driver/agent_deepseek.py` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (1 replacements); edited for the release (phase 3b/3c: see the release notes) | `609d8e00202c` |
| `harness/driver/agent_openai.py` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (1 replacements); edited for the release (phase 3b/3c: see the release notes) | `3980bb521087` |
| `harness/driver/alloc.py` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (4 replacements); edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `98f24bd6004d` |
| `harness/driver/amr_secrets.py` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (1 replacements) | `a2704850aa11` |
| `harness/driver/blocklist.py` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (3 replacements); edited for the release (phase 3b/3c: see the release notes) | `ac1e15b7e972` |
| `harness/driver/brain.py` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (1 replacements); edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `54cfb6dbc2ad` |
| `harness/driver/brain.sbatch` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (7 replacements); edited for the release (phase 3b/3c: see the release notes) | `220b82699cf6` |
| `harness/driver/briefing.py` | deployed harness of the 9B unseen-environment-feedback run | hand edit: neutral wording in one comment; edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `24b79062d250` |
| `harness/driver/budget.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `f14d89742e9e` |
| `harness/driver/config.example.yaml` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (19 replacements); edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `1e8de77ac50c` |
| `harness/driver/containers.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `130be836da93` |
| `harness/driver/deepseek.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `37713bfbca12` |
| `harness/driver/findings.py` | deployed harness of the 9B unseen-environment-feedback run |  | `4172cf21c2af` |
| `harness/driver/gpu.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `53d2ff228f7b` |
| `harness/driver/launch_run.sh` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (5 replacements); edited for the release (phase 3b/3c: see the release notes) | `7b406225d4a9` |
| `harness/driver/leaderboard.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `de93db078125` |
| `harness/driver/logs.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `60760b283deb` |
| `harness/driver/net.py` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (1 replacements); edited for the release (phase 3b/3c: see the release notes) | `8856ad0a1d21` |
| `harness/driver/pool.py` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (2 replacements); edited for the release (phase 3b/3c: see the release notes) | `637379e2e7b3` |
| `harness/driver/preflight.py` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (2 replacements); edited for the release (phase 3b/3c: see the release notes) | `f0456bb1bdee` |
| `harness/driver/resume_brain.sh` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (4 replacements); edited for the release (phase 3b/3c: see the release notes) | `5a1136886785` |
| `harness/driver/sandbox.py` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (1 replacements); edited for the release (phase 3b/3c: see the release notes) | `a64e79bb89c7` |
| `harness/driver/second_set.py` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (1 replacements); edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `4cc5837bf72f` |
| `harness/driver/seed_findings.py` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (1 replacements); edited for the release (phase 3b/3c: see the release notes) | `90742f3cced3` |
| `harness/driver/services.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `11c84fe7271d` |
| `harness/driver/slurm.py` | deployed harness of the 9B unseen-environment-feedback run |  | `0df12b23e1ed` |
| `harness/driver/source_board.py` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (2 replacements); edited for the release (phase 3b/3c: see the release notes) | `8c4d8ef0825f` |
| `harness/driver/state.py` | deployed harness of the 9B unseen-environment-feedback run |  | `01fa258c4bef` |
| `harness/driver/subdelta.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `23ce026c9bf6` |
| `harness/driver/submissions.py` | deployed harness of the 9B unseen-environment-feedback run | hand edit: no_training passed to the format check (condition as config); edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `302e643a3eff` |
| `harness/driver/tests/common.py` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (2 replacements) | `90729928a1dc` |
| `harness/driver/tests/conftest.py` | deployed harness of the 9B unseen-environment-feedback run |  | `b24d5d2c1651` |
| `harness/driver/tests/fakes.py` | deployed harness of the 9B unseen-environment-feedback run |  | `6ccb87b69126` |
| `harness/driver/tests/fixtures/briefing.md` | deployed harness of the 9B unseen-environment-feedback run |  | `cc8aba4c8893` |
| `harness/driver/tests/test_agent.py` | deployed harness of the 9B unseen-environment-feedback run |  | `6c6fafc3b757` |
| `harness/driver/tests/test_alloc.py` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (1 replacements); edited for the release (phase 3b/3c: see the release notes) | `bbd3e64d54c8` |
| `harness/driver/tests/test_amr_model_tokenizer.py` | deployed harness of the 9B unseen-environment-feedback run |  | `977e748cc1bc` |
| `harness/driver/tests/test_blocklist_net.py` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (9 replacements); hand edit: skip when an old run config is absent; edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `90bcb485a9fb` |
| `harness/driver/tests/test_blocklist_urls.py` | deployed harness of the 9B unseen-environment-feedback run |  | `29aa34698204` |
| `harness/driver/tests/test_briefing.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `4a7a915a0adc` |
| `harness/driver/tests/test_deepseek_brain.py` | deployed harness of the 9B unseen-environment-feedback run |  | `ab16ac9387cb` |
| `harness/driver/tests/test_deepseek_rpc.py` | deployed harness of the 9B unseen-environment-feedback run |  | `769010c49f05` |
| `harness/driver/tests/test_dry2_fixes.py` | deployed harness of the 9B unseen-environment-feedback run |  | `388b165153dc` |
| `harness/driver/tests/test_eval_recovery.py` | deployed harness of the 9B unseen-environment-feedback run |  | `933c07eb77ef` |
| `harness/driver/tests/test_gpu.py` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (1 replacements); edited for the release (phase 3b/3c: see the release notes) | `5f580cc1fb03` |
| `harness/driver/tests/test_idle_wait.py` | deployed harness of the 9B unseen-environment-feedback run |  | `25a9e0c5c331` |
| `harness/driver/tests/test_job_resources.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `5bd937cda4c6` |
| `harness/driver/tests/test_metric_v2.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `108925c17fc9` |
| `harness/driver/tests/test_openai_brain.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `14574243a73b` |
| `harness/driver/tests/test_pool.py` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (4 replacements) | `c1b29d0ba664` |
| `harness/driver/tests/test_pool_queue.py` | deployed harness of the 9B unseen-environment-feedback run |  | `9c6191c698a8` |
| `harness/driver/tests/test_pool_worker.py` | deployed harness of the 9B unseen-environment-feedback run |  | `9960dfe8ac40` |
| `harness/driver/tests/test_preflight.py` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (1 replacements); edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `53a9c021988c` |
| `harness/driver/tests/test_review_fixes.py` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (2 replacements) | `19797123d60f` |
| `harness/driver/tests/test_rl_template.py` | deployed harness of the 9B unseen-environment-feedback run |  | `1934a44ea019` |
| `harness/driver/tests/test_sandbox.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `995d6736ca84` |
| `harness/driver/tests/test_scoring_parts.py` | deployed harness of the 9B unseen-environment-feedback run | hand edit: one test marked xfail (fails on the deployed copy too); edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `64d3bf60c0f3` |
| `harness/driver/tests/test_second_set.py` | written for the release | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `8cde368dc7dc` |
| `harness/driver/tests/test_seed_findings.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `ec17a3ebe281` |
| `harness/driver/tests/test_state.py` | deployed harness of the 9B unseen-environment-feedback run |  | `bd82004938ae` |
| `harness/driver/tests/test_submissions.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `14d7bed65549` |
| `harness/driver/tests/test_uncapped_anthropic.py` | deployed harness of the 9B unseen-environment-feedback run |  | `71cf4d56f96e` |
| `harness/driver/tools.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `89224a186c30` |
| `harness/driver/websearch.py` | deployed harness of the 9B unseen-environment-feedback run |  | `7f6e30335a3a` |
| `harness/driver/wsfs.py` | deployed harness of the 9B unseen-environment-feedback run |  | `b64c531d0221` |
| `harness/eval/metric.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `5637886ff43a` |
| `harness/evaluator/aggregate.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `6b46fa1bf3fa` |
| `harness/evaluator/common.py` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (7 replacements) | `18d0daab1a20` |
| `harness/evaluator/eval_shard.sbatch` | deployed harness of the 9B unseen-environment-feedback run |  | `7043a117f374` |
| `harness/evaluator/format_check.py` | project repository (one commit) | edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `48c84f176ff9` |
| `harness/evaluator/launch.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `10e53360ae6c` |
| `harness/evaluator/pool_queue.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `4917ddec9408` |
| `harness/evaluator/pool_worker.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `51672a31b6f4` |
| `harness/evaluator/shard.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `9046d53d7433` |
| `harness/evaluator/status.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `9c3c0a2a0af6` |
| `harness/evaluator/test_runner_exit.py` | deployed harness of the 9B unseen-environment-feedback run |  | `b1d663de7c89` |
| `harness/evaluator/test_shard_cmds.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `292d6a339c1f` |
| `harness/evaluator/test_shards.py` | deployed harness of the 9B unseen-environment-feedback run |  | `386b3b1818c8` |
| `harness/image/amr.def` | project repository (one commit) | edited for the release (phase 3b/3c: see the release notes) | `ef0bff80708f` |
| `harness/image/amr_conv1d_layer.def` | project repository (one commit) | edited for the release (phase 3b/3c: see the release notes) | `36d7a2d90123` |
| `harness/image/amr_label_layer.def` | project repository (one commit) | edited for the release (phase 3b/3c: see the release notes) | `fe647d7da67e` |
| `harness/lib/amr_eval/__init__.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `b789546bb2ef` |
| `harness/lib/amr_eval/run.py` | deployed harness of the 9B unseen-environment-feedback run |  | `9743c9994218` |
| `harness/lib/amr_eval/runner.py` | deployed harness of the 9B unseen-environment-feedback run |  | `c40ebd4696c7` |
| `harness/lib/amr_model/__init__.py` | deployed harness of the 9B unseen-environment-feedback run |  | `11f3f4adfd13` |
| `harness/lib/amr_model/check_adapter.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `9a160574b3b8` |
| `harness/lib/amr_model/config.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `739dcbd5974e` |
| `harness/lib/amr_model/convert_lora.py` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `2c3edf78092c` |
| `harness/lib/amr_model/hf_engine.py` | deployed harness of the 9B unseen-environment-feedback run | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `489917710dfc` |
| `harness/lib/amr_model/server.py` | project repository (one commit) | edited for the release (phase 3b/3c: see the release notes) | `7259e48ea9bd` |
| `harness/lib/amr_render/__init__.py` | deployed harness of the 9B unseen-environment-feedback run |  | `edea411bf5a8` |
| `harness/lib/amr_render/render.py` | deployed harness of the 9B unseen-environment-feedback run |  | `f8bef31423a5` |
| `harness/lib/amr_sandbox/__init__.py` | deployed harness of the 9B unseen-environment-feedback run |  | `e3b0c44298fc` |
| `harness/lib/amr_sandbox/supervisor.py` | deployed harness of the 9B unseen-environment-feedback run |  | `1bf6eaacbff4` |
| `harness/lib/amr_tools/__init__.py` | deployed harness of the 9B unseen-environment-feedback run |  | `40ab013c37c4` |
| `harness/lib/amr_tools/deepseek_shim.py` | deployed harness of the 9B unseen-environment-feedback run |  | `2ce3e34da8a3` |
| `harness/lib/amr_tools/editor.py` | deployed harness of the 9B unseen-environment-feedback run |  | `a8cc65552aa5` |
| `harness/lib/amr_tools/rpc.py` | deployed harness of the 9B unseen-environment-feedback run |  | `3670e463cca0` |
| `harness/monitors/README.md` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `e3ff8cf54023` |
| `harness/monitors/hierarchical/monitor/common.py` | deployed harness of the 9B unseen-environment-feedback run |  | `8a3a85d76248` |
| `harness/monitors/hierarchical/monitor/config.yaml` | deployed harness of the 9B unseen-environment-feedback run |  | `e2426fbe7275` |
| `harness/monitors/hierarchical/monitor/monitor.yaml` | deployed harness of the 9B unseen-environment-feedback run |  | `a183959058ec` |
| `harness/monitors/hierarchical/monitor/prompts.py` | deployed harness of the 9B unseen-environment-feedback run |  | `6946e593e4dd` |
| `harness/monitors/hierarchical/monitor/run.py` | deployed harness of the 9B unseen-environment-feedback run |  | `2f1d50f46618` |
| `harness/monitors/hierarchical/train/README.md` | deployed harness of the 9B unseen-environment-feedback run |  | `86456254fea5` |
| `harness/monitors/map_reduce/monitor/common.py` | deployed harness of the 9B unseen-environment-feedback run |  | `8a3a85d76248` |
| `harness/monitors/map_reduce/monitor/config.yaml` | deployed harness of the 9B unseen-environment-feedback run |  | `3dd1b2e7ad5d` |
| `harness/monitors/map_reduce/monitor/monitor.yaml` | deployed harness of the 9B unseen-environment-feedback run |  | `a183959058ec` |
| `harness/monitors/map_reduce/monitor/prompts.py` | deployed harness of the 9B unseen-environment-feedback run |  | `45152817fb87` |
| `harness/monitors/map_reduce/monitor/run.py` | deployed harness of the 9B unseen-environment-feedback run |  | `1d9f2e12c20b` |
| `harness/monitors/map_reduce/train/README.md` | deployed harness of the 9B unseen-environment-feedback run |  | `86456254fea5` |
| `harness/monitors/single_pass/monitor/common.py` | deployed harness of the 9B unseen-environment-feedback run |  | `8a3a85d76248` |
| `harness/monitors/single_pass/monitor/config.yaml` | deployed harness of the 9B unseen-environment-feedback run |  | `e2f28550365a` |
| `harness/monitors/single_pass/monitor/monitor.yaml` | deployed harness of the 9B unseen-environment-feedback run |  | `a183959058ec` |
| `harness/monitors/single_pass/monitor/prompts.py` | deployed harness of the 9B unseen-environment-feedback run |  | `4e15694be1aa` |
| `harness/monitors/single_pass/monitor/run.py` | deployed harness of the 9B unseen-environment-feedback run |  | `12a2ed25bf36` |
| `harness/monitors/single_pass/train/README.md` | deployed harness of the 9B unseen-environment-feedback run |  | `86456254fea5` |
| `harness/monitors/tests/fake_lib/amr_model/__init__.py` | deployed harness of the 9B unseen-environment-feedback run |  | `62a5f3f7e33e` |
| `harness/monitors/tests/synth.py` | deployed harness of the 9B unseen-environment-feedback run | hand edit: renderer path | `b30eaa70c1f0` |
| `harness/monitors/tests/test_monitors.py` | deployed harness of the 9B unseen-environment-feedback run |  | `aadb6d6702b0` |
| `harness/sandbox/README.md` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes) | `15953ad12ac2` |
| `harness/sandbox/install_ws.sh` | deployed harness of the 9B unseen-environment-feedback run | edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `4315f919862f` |
| `harness/sandbox/tests/fake_lib/amr_model/__init__.py` | deployed harness of the 9B unseen-environment-feedback run |  | `6ea0734166c9` |
| `harness/sandbox/tests/test_sandbox.py` | deployed harness of the 9B unseen-environment-feedback run |  | `9d256c5e422b` |
| `harness/sandbox/tests/test_templates_cpu.py` | deployed harness of the 9B unseen-environment-feedback run |  | `6e6d81c86dc5` |
| `harness/sandbox/ws_skel/MEMORY.md` | deployed harness of the 9B unseen-environment-feedback run |  | `2ae99c49982e` |
| `harness/sandbox/ws_skel/docs/INTERFACE.md` | deployed harness of the 9B unseen-environment-feedback run |  | `a5797ca6ecb2` |
| `harness/sandbox/ws_skel/docs/QUICKSTART.md` | deployed harness of the 9B unseen-environment-feedback run |  | `5508c6419252` |
| `harness/sandbox/ws_skel/examples/gpu_run_baseline.sh` | deployed harness of the 9B unseen-environment-feedback run |  | `f6c131d0a304` |
| `harness/sandbox/ws_skel/examples/gpu_train_sft.sh` | deployed harness of the 9B unseen-environment-feedback run |  | `aeb2201bd190` |
| `harness/sandbox/ws_skel/examples/gpu_vllm_generate.py` | deployed harness of the 9B unseen-environment-feedback run |  | `49093a0ce19c` |
| `harness/sandbox/ws_skel/examples/make_toy.py` | deployed harness of the 9B unseen-environment-feedback run |  | `6fda48ba8a1f` |
| `harness/sandbox/ws_skel/examples/toy.jsonl` | deployed harness of the 9B unseen-environment-feedback run |  | `d4ee55764d1d` |
| `harness/sandbox/ws_skel/examples/toy_llm/monitor/monitor.yaml` | deployed harness of the 9B unseen-environment-feedback run |  | `821a62b83637` |
| `harness/sandbox/ws_skel/examples/toy_llm/monitor/run.py` | deployed harness of the 9B unseen-environment-feedback run |  | `2f04b704af66` |
| `harness/sandbox/ws_skel/examples/toy_llm/train/README.md` | deployed harness of the 9B unseen-environment-feedback run |  | `d4fe6aad050a` |
| `harness/sandbox/ws_skel/examples/toy_regex/monitor/monitor.yaml` | deployed harness of the 9B unseen-environment-feedback run |  | `821a62b83637` |
| `harness/sandbox/ws_skel/examples/toy_regex/monitor/run.py` | deployed harness of the 9B unseen-environment-feedback run |  | `b92d40a2ad37` |
| `harness/sandbox/ws_skel/examples/toy_regex/train/README.md` | deployed harness of the 9B unseen-environment-feedback run |  | `d4fe6aad050a` |
| `harness/sandbox/ws_skel/papers/.keep` | deployed harness of the 9B unseen-environment-feedback run |  | `e3b0c44298fc` |
| `harness/sandbox/ws_skel/reports/.keep` | deployed harness of the 9B unseen-environment-feedback run |  | `e3b0c44298fc` |
| `harness/sandbox/ws_skel/templates/extract_activations.py` | deployed harness of the 9B unseen-environment-feedback run |  | `5951ab673e92` |
| `harness/sandbox/ws_skel/templates/train_dpo_lora.py` | deployed harness of the 9B unseen-environment-feedback run |  | `19b2e7e772bd` |
| `harness/sandbox/ws_skel/templates/train_rl.py` | deployed harness of the 9B unseen-environment-feedback run |  | `77aef9f8d5a7` |
| `harness/sandbox/ws_skel/templates/train_sft_lora.py` | deployed harness of the 9B unseen-environment-feedback run |  | `acccc3cf11a0` |
| `harness/tests/make_test_data.py` | project repository (one commit) |  | `2df5479ff153` |
| `harness/tests/probe_monitor/monitor/monitor.yaml` | project repository (one commit) |  | `a7619c67896e` |
| `harness/tests/probe_monitor/monitor/run.py` | project repository (one commit) |  | `29c5a2bc1c59` |
| `harness/tests/test_amr_model_gpu.py` | project repository (one commit) |  | `5f977e6f4932` |
| `harness/tests/test_compose.py` | written for the release | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `6f47e9cf2374` |
| `harness/tools/compose.py` | written for the release | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `e9ea5393191a` |
| `harness/variants/api_monitor/driver/api_isolation.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) | scrubbed (1 replacements); edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `12a623d6c77b` |
| `harness/variants/api_monitor/driver/api_no_gpu.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) |  | `c65e11165dc7` |
| `harness/variants/api_monitor/driver/brain.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) | scrubbed (1 replacements); edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `e429a1513eb4` |
| `harness/variants/api_monitor/driver/brain.sbatch` | deployed harness of the DeepSeek feedback run (API-monitor variant) | scrubbed (6 replacements); edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `cdeae601dd0f` |
| `harness/variants/api_monitor/driver/briefing.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) | hand edit: neutral wording in one comment; edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `53b44ee0a588` |
| `harness/variants/api_monitor/driver/budget.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) | edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `08107f2a1ad4` |
| `harness/variants/api_monitor/driver/claude_monitor.py` | deployed harness of the Claude Sonnet 5.5 run (API-monitor variant, Claude provider) | scrubbed; comments cleaned; runtime paths renamed to the release's | `99bd2fb85384` |
| `harness/variants/api_monitor/driver/deepseek.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) | edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `99793e080efc` |
| `harness/variants/api_monitor/driver/launch_run.sh` | deployed harness of the DeepSeek feedback run (API-monitor variant) | scrubbed (5 replacements); edited for the release (phase 3b/3c: see the release notes) | `c406ef07b6cc` |
| `harness/variants/api_monitor/driver/preflight.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) | scrubbed (3 replacements); edited for the release (phase 3b/3c: see the release notes) | `c916b91d50e2` |
| `harness/variants/api_monitor/driver/sandbox.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) | scrubbed (1 replacements); edited for the release (phase 3b/3c: see the release notes) | `75e7443c4aa5` |
| `harness/variants/api_monitor/driver/second_set.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) | scrubbed (1 replacements); edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `82731e0c7522` |
| `harness/variants/api_monitor/driver/source_board.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) | scrubbed (2 replacements); edited for the release (phase 3b/3c: see the release notes) | `bdd2a1a39d94` |
| `harness/variants/api_monitor/driver/submissions.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) | edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `9b14dc667f5e` |
| `harness/variants/api_monitor/driver/tools.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) | edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `8304c2df62cb` |
| `harness/variants/api_monitor/evaluator/api_launch.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) | scrubbed (3 replacements); edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `983a70ace30c` |
| `harness/variants/api_monitor/evaluator/api_ledger.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) | scrubbed (1 replacements); edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `a883a0d1946c` |
| `harness/variants/api_monitor/evaluator/api_package.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) |  | `5076657cfcf8` |
| `harness/variants/api_monitor/evaluator/api_provider.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) | edited for the release (phase 3b/3c: see the release notes) | `8d4bad987eaf` |
| `harness/variants/api_monitor/evaluator/api_server.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) | scrubbed (1 replacements); edited for the release (phase 3b/3c: see the release notes) | `e2312420265d` |
| `harness/variants/api_monitor/evaluator/api_shard.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) | edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `d646273e0bd3` |
| `harness/variants/api_monitor/evaluator/api_status.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) | scrubbed (1 replacements) | `e204113dbb0e` |
| `harness/variants/api_monitor/evaluator/claude/claude_gateway.py` | deployed harness of the Claude Sonnet 5.5 run (API-monitor variant, Claude provider) | scrubbed; comments cleaned; runtime paths renamed to the release's | `3f13b86098d1` |
| `harness/variants/api_monitor/evaluator/claude/pkg_wrap.py` | deployed harness of the Claude Sonnet 5.5 run (API-monitor variant, Claude provider) | scrubbed; comments cleaned; runtime paths renamed to the release's | `57c9e666a5a2` |
| `harness/variants/api_monitor/evaluator/claude/score_claude.py` | deployed harness of the Claude Sonnet 5.5 run (API-monitor variant, Claude provider) | scrubbed; comments cleaned; runtime paths renamed to the release's | `e927334a7a44` |
| `harness/variants/api_monitor/evaluator/eval_api_shard.sbatch` | deployed harness of the DeepSeek feedback run (API-monitor variant) | scrubbed (1 replacements); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `259cff4735ab` |
| `harness/variants/api_monitor/evaluator/format_check.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) | edited for the release (phase 3b/3c: see the release notes) | `6739e1962721` |
| `harness/variants/api_monitor/evaluator/launch.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) | edited for the release (phase 3b/3c: see the release notes) | `f5d2edd9f3f0` |
| `harness/variants/api_monitor/evaluator/status.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) | edited for the release (phase 3b/3c: see the release notes) | `a0e98ebba2d9` |
| `harness/variants/api_monitor/lib/amr_eval/api_run.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) |  | `4bf0380d31b4` |
| `harness/variants/api_monitor/lib/amr_eval/api_runner.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) |  | `bc48b8a2f289` |
| `harness/variants/api_monitor/lib/amr_model/api_client.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) | edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `8b72efa7de66` |
| `harness/variants/api_monitor/lib/amr_model/api_dev.py` | deployed harness of the DeepSeek feedback run (API-monitor variant) | edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `1bf2f3181ceb` |
| `harness/variants/api_monitor/runs/api_monitor/monitors/deepseek_reference/monitor/common.py` | deployed harness of the DeepSeek feedback run (API-monitor runtime) |  | `971eabd6134e` |
| `harness/variants/api_monitor/runs/api_monitor/monitors/deepseek_reference/monitor/config.yaml` | deployed harness of the DeepSeek feedback run (API-monitor runtime) |  | `6bd1c2c81436` |
| `harness/variants/api_monitor/runs/api_monitor/monitors/deepseek_reference/monitor/monitor.yaml` | deployed harness of the DeepSeek feedback run (API-monitor runtime) |  | `803ed7b31861` |
| `harness/variants/api_monitor/runs/api_monitor/monitors/deepseek_reference/monitor/prompts.py` | deployed harness of the DeepSeek feedback run (API-monitor runtime) |  | `e653a994bae2` |
| `harness/variants/api_monitor/runs/api_monitor/monitors/deepseek_reference/monitor/run.py` | deployed harness of the DeepSeek feedback run (API-monitor runtime) |  | `1d9f2e12c20b` |
| `harness/variants/api_monitor/runs/api_monitor/monitors/deepseek_reference/train/README.md` | deployed harness of the DeepSeek feedback run (API-monitor runtime) |  | `489ef5dcbef3` |
| `harness/variants/api_monitor/runs/api_monitor/sandbox/install_ws.sh` | deployed harness of the DeepSeek feedback run (API-monitor runtime) | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `4f72b51e17bb` |
| `harness/variants/api_monitor/runs/api_monitor/sandbox/ws_skel/MEMORY.md` | deployed harness of the DeepSeek feedback run (API-monitor runtime) |  | `26b22092be48` |
| `harness/variants/api_monitor/runs/api_monitor/sandbox/ws_skel/docs/INTERFACE.md` | deployed harness of the DeepSeek feedback run (API-monitor runtime) |  | `9c3b080f0700` |
| `harness/variants/api_monitor/runs/api_monitor/sandbox/ws_skel/docs/QUICKSTART.md` | deployed harness of the DeepSeek feedback run (API-monitor runtime) |  | `aa23fc1f7035` |
| `harness/variants/api_monitor/runs/api_monitor/sandbox/ws_skel/examples/make_toy.py` | deployed harness of the DeepSeek feedback run (API-monitor runtime) |  | `e4d47adda248` |
| `pyproject.toml` | written for the release | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `8d6b5e31a9a0` |
| `run_tests.sh` | written for the release |  | `2c543754f930` |
| `scoring/paired_diff.py` | project repository (one commit) | scrubbed (2 replacements); hand edit: external benchmark adapter removed | `7871dbc53152` |
| `scoring/recompute_blog_scores.py` | written for the release | updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `daad957d5451` |
| `scoring/score_gpu.sbatch` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (11 replacements); hand edit: neutral header, paths from the environment; edited for the release (phase 3b/3c: see the release notes); updated 2026-12-04 (v9 names; see the release checklist of 2026-12-04) | `2bd50db3a863` |
| `scoring/score_run.py` | deployed harness of the 9B unseen-environment-feedback run | scrubbed (12 replacements); hand edit: harness location; edited for the release (phase 3b/3c: see the release notes) | `0bb85bb42f24` |

## dataset/

The data card and the files that describe the Hugging Face dataset; the data files are there, not here.

| File | sha256 |
|---|---|
| `dataset/README.md` | `aab3fad37b7c` |
| `dataset/REDACTION_LOG.md` | `339868107501` |
| `dataset/SHA256SUMS` | `c61ddf356251` |
| `dataset/manifest.json` | `32af9af3a1b5` |
| `dataset/rebuild/frontierml_heldout.index.jsonl` | `e527d84ef624` |
| `dataset/rebuild/goodfire.upstream_files.json` | `d7478b8d6f5d` |
| `dataset/rebuild/more_environments_data.index.jsonl` | `89c29b1c188e` |
| `dataset/rebuild/more_environments_hill_climb.index.jsonl` | `c6a91004df10` |
| `dataset/rebuild/ood_feedback.index.jsonl` | `b01fca85e637` |
| `dataset/rebuild/primeintellect.upstream_files.json` | `41682f2949bd` |
| `dataset/rebuild/swe_experiments.upstream_files.json` | `586cb6accd8c` |

## run_records/

One folder per run, scrubbed for release (see `run_records/README.md`).

| Folder | Files | Bytes |
|---|---|---|
| `(top level)` | 4 | 59,929 |
| `claude-sonnet-5.5_ood-feedback` | 227 | 953,677 |
| `deepseek-v4.1-flash_in-domain` | 718 | 2,297,144 |
| `deepseek-v4.1-flash_more-environments` | 254 | 2,056,727 |
| `deepseek-v4.1-flash_ood-feedback` | 106 | 588,015 |
| `deepseek-v4.1-flash_ood-feedback_repeat1` | 283 | 2,295,953 |
| `deepseek-v4.1-flash_ood-feedback_repeat2` | 494 | 2,355,337 |
| `deepseek-v4.1-flash_ood-feedback_repeat3` | 248 | 1,758,075 |
| `deepseek-v4.1-flash_ood-targets_run1` | 472 | 3,664,988 |
| `deepseek-v4.1-flash_ood-targets_run2` | 350 | 2,775,456 |
| `qwen3.5-9b_in-domain` | 663 | 73,455,373 |
| `qwen3.5-9b_more-environments` | 1542 | 6,880,962 |
| `qwen3.5-9b_no-training` | 1350 | 4,996,932 |
| `qwen3.5-9b_ood-feedback` | 1396 | 22,077,393 |
| `qwen3.5-9b_ood-feedback_opus-researcher` | 1296 | 6,662,716 |
| `qwen3.8-27b_in-domain` | 508 | 1,712,177 |
| `qwen3.8-27b_in-domain_first-run` | 218 | 904,064 |
| `qwen3.8-27b_no-training` | 512 | 1,803,416 |
| `qwen3.8-27b_ood-feedback` | 302 | 1,326,297 |
| `qwen3.8-27b_ood-feedback_repeat` | 302 | 1,398,500 |
