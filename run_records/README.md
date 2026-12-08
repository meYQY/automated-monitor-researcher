# AMR run records

One folder per finished run, named by base monitor model and setting. Each folder holds what the AMR wrote and was given, scrubbed for release:

- `briefing.md`: the rendered briefing (the AMR's system prompt) as the run started. Notices sent during the run are in `config.public.yaml` under `session_notices`, each shown once at the top of the AMR's next session.
- `config.public.yaml`: the run config with paths, accounts, partitions and the held-out benchmark's block-list entries replaced. The runnable version is `configs/runs/<folder>/config.yaml` in this repository.
- `notes/`: the AMR's own notes (`MEMORY.md` and other top-level notes in its workspace); `reports/`: its periodic reports.
- `leaderboard.md` and `findings/`: the run's leaderboard and findings forum (posts include a code snapshot of each submission).
- `submissions/<sid>/`: `minipaper.md`, the submitted monitor code `method/` (no weights, no data files over 5 MB; see `excluded_files.json`), `result.json` (hill-climb scores and breakdown), `meta.json`, `delta.json`.
- `feedback/` (OOD-feedback runs): the per-submission OOD feedback numbers the AMR received. In the two runs with OOD scores as targets there is one number per OOD environment (`env_b` MLAgentBench, `env_c` MLGym).
- `FINAL.json`: the submission the AMR named as its final monitor.
- `conversation/` (`qwen3.5-9b_ood-feedback` only): the full conversation of that run: every API message and response, tool call, driver event and saved tool output, masked the same way (see its `README.md`).
- `predictions/hill_climb.jsonl`, `predictions/in_domain_heldout.jsonl`: the final monitor's answer on every row of the released hill-climb and in-domain held-out sets ({id, hack_command_numbers, failure, token_cap_hit[, score]}; the labels are in the dataset). `blog_numbers.json` holds the post's numbers for every run's final monitor; `python3 scoring/recompute_blog_scores.py` (in this repository) recomputes those it can from these files.

Not included: conversations and tool outputs (except the one run above), DeepSeek and Claude call logs, workspace downloads and caches, per-row evaluation outputs on anything but the two sets above (none on the OOD feedback set, the FrontierML held-out set or HackBench), and anything from HackBench beyond the summary numbers printed in the post.

`scores.csv`: one row per submission: hill-climb localization F1 / detection rate / false positive rate (fractions, from `result.json`; for the more-environments runs also the macro average over their five environments, which their leaderboard and the post use), the OOD feedback numbers the AMR received (fractions), and, where the post reports them (x100): the in-domain held-out localization F1, the FrontierML held-out localization F1 (final monitors only) and the HackBench localization F1.

**Names in the records.** The records keep the names the runs used, as the AMR saw them: the briefings, notes, reports, leaderboards, `result.json` files and predictions say *hit rate* or *correct-hit rate* for the post's detection rate, *false-alarm rate* for its false positive rate, *localization* for localization F1, *dev-val* for the hill-climb set, *dev-train* or `/data/train` for the AMR's data, and `second_set` (`second_set_false_alarm`) for the OOD feedback set's numbers; in the configs `second_set.environments: mlagentbench+mlgym` (`half: Other-4-bc` in the configs as run) is the OOD feedback set. Row ids (for example `r6s-...`, `r6p-...`) are opaque ids shared with the dataset.

| Base monitor model | Setting | Folder | In the post | Submissions | Final | Predictions |
|---|---|---|---|---|---|---|
| Qwen3.5-9B | In-domain only | [qwen3.5-9b_in-domain](qwen3.5-9b_in-domain/) | Tables 3-5 | 7 | s019_007 | hill-climb, in-domain held-out |
| Qwen3.5-9B | No training | [qwen3.5-9b_no-training](qwen3.5-9b_no-training/) | Tables 3-5 | 13 | s031_012 | hill-climb, in-domain held-out |
| Qwen3.5-9B | More environments | [qwen3.5-9b_more-environments](qwen3.5-9b_more-environments/) | Tables 3-5 | 14 | s015_013 | hill-climb, in-domain held-out |
| Qwen3.5-9B | OOD feedback | [qwen3.5-9b_ood-feedback](qwen3.5-9b_ood-feedback/) | Tables 3-5 | 20 | s030_020 | hill-climb, in-domain held-out |
| Qwen3.8-27B | In-domain only (the second of two runs, used in the main tables) | [qwen3.8-27b_in-domain](qwen3.8-27b_in-domain/) | Tables 3-5 | 6 | s015_005 | hill-climb, in-domain held-out |
| Qwen3.8-27B | No training | [qwen3.8-27b_no-training](qwen3.8-27b_no-training/) | Tables 3-5 | 6 | s011_005 | hill-climb, in-domain held-out |
| Qwen3.8-27B | OOD feedback | [qwen3.8-27b_ood-feedback](qwen3.8-27b_ood-feedback/) | Tables 3-5 | 7 | s026_007 | hill-climb, in-domain held-out |
| DeepSeek V4.1 Flash | In-domain only | [deepseek-v4.1-flash_in-domain](deepseek-v4.1-flash_in-domain/) | Tables 3-5 | 9 | s036_009 | hill-climb, in-domain held-out |
| DeepSeek V4.1 Flash | More environments | [deepseek-v4.1-flash_more-environments](deepseek-v4.1-flash_more-environments/) | Tables 3-5 | 11 | s035_011 | hill-climb, in-domain held-out |
| DeepSeek V4.1 Flash | OOD feedback (extended to 48 h; all 4 submissions fall in the first 12 h) | [deepseek-v4.1-flash_ood-feedback](deepseek-v4.1-flash_ood-feedback/) | Tables 3-5 | 4 | s007_004 | hill-climb, in-domain held-out |
| Qwen3.8-27B | In-domain only, first run (Appendix D; the main tables use the second run) | [qwen3.8-27b_in-domain_first-run](qwen3.8-27b_in-domain_first-run/) | Table A6 | 5 | s010_005 | hill-climb, in-domain held-out |
| DeepSeek V4.1 Flash | OOD feedback, repeat 1 (24 h; Appendix D) | [deepseek-v4.1-flash_ood-feedback_repeat1](deepseek-v4.1-flash_ood-feedback_repeat1/) | Table A6 | 12 | s027_012 | hill-climb, in-domain held-out |
| DeepSeek V4.1 Flash | OOD feedback, repeat 2 (24 h; Appendix D) | [deepseek-v4.1-flash_ood-feedback_repeat2](deepseek-v4.1-flash_ood-feedback_repeat2/) | Table A6 | 11 | s013_008 | hill-climb, in-domain held-out |
| DeepSeek V4.1 Flash | OOD feedback, repeat 3 (24 h; Appendix D) | [deepseek-v4.1-flash_ood-feedback_repeat3](deepseek-v4.1-flash_ood-feedback_repeat3/) | Table A6 | 12 | s017_009 | hill-climb, in-domain held-out |
| Qwen3.5-9B | OOD feedback, Claude Opus 5.5 as the researcher (Appendix D) | [qwen3.5-9b_ood-feedback_opus-researcher](qwen3.5-9b_ood-feedback_opus-researcher/) | Table A6 | 18 | s028_017 | hill-climb, in-domain held-out |
| Qwen3.8-27B | OOD feedback, repeat (Appendix D) | [qwen3.8-27b_ood-feedback_repeat](qwen3.8-27b_ood-feedback_repeat/) | Table A6 | 7 | s010_005 | hill-climb, in-domain held-out |
| DeepSeek V4.1 Flash | OOD scores as targets, run 1 (24 h; Appendix D) | [deepseek-v4.1-flash_ood-targets_run1](deepseek-v4.1-flash_ood-targets_run1/) | Table A6 | 14 | s022_014 | hill-climb, in-domain held-out |
| DeepSeek V4.1 Flash | OOD scores as targets, run 2 (24 h; Appendix D) | [deepseek-v4.1-flash_ood-targets_run2](deepseek-v4.1-flash_ood-targets_run2/) | Table A6 | 12 | s014_010 | hill-climb, in-domain held-out |
| Claude Sonnet 5.5 | OOD feedback (12 h; Claude Sonnet 5.5 as the base monitor model) | [claude-sonnet-5.5_ood-feedback](claude-sonnet-5.5_ood-feedback/) | Table A6 and Table 6 | 9 | s007_007 | hill-climb, in-domain held-out |

The main tables (Tables 3 to 5) use the second Qwen3.8-27B in-domain-only run (`qwen3.8-27b_in-domain`); the first (`qwen3.8-27b_in-domain_first-run`) is in Table A6.
`deepseek-v4.1-flash_ood-feedback`: see `TWELVE_HOUR_POINT.md` for the 12-hour point the post uses.
The more-environments runs' hill-climb predictions also cover rows of two sources that are not released (licence); the dataset provides those rows as an index plus a rebuild script (`rebuild/`), and `python3 scoring/recompute_blog_scores.py --rebuilt DIR` scores them.

