# Release notes

Version 0.1.0. This repository accompanies the post *Automated Monitor Researcher* (Qiyang Yao and Xinpeng Wang,
New York University). The dataset is on Hugging Face as `QiyangYao/amr-reward-hacking-trajectories` ("AMR
Reward-Hacking Trajectories").

## What is here

| Path | Contents |
|---|---|
| `harness/` | the AMR harness: the driver (the AMR's agent loop, tools, budgets, GPU jobs, submissions), the isolated evaluator, the sandbox, the three reference monitors, `tools/compose.py`, and the API-monitor variant (`variants/api_monitor/`: DeepSeek V4.1 Flash, and Claude Sonnet 5.5 with `monitor_provider: claude`, which scores through the batch API) |
| `configs/runs/` | the config and briefing template of each of the 19 runs the post reports: the 10 runs of the main tables and the 9 of Table A6 (the Claude Sonnet 5.5 run is also in Table 6). The two runs with OOD scores as targets have their own briefings. `configs/runs/README.md` maps folders to the post and lists what else differs |
| `run_records/` | one folder per run: the briefing, the config as run, the AMR's notes and reports, the findings forum and leaderboard, every submission's mini-paper and monitor code (no weights), the hill-climb scores, the OOD feedback numbers it received, the final monitor, and the final monitor's per-row answers on the hill-climb and in-domain held-out sets; the full conversation of one run (`qwen3.5-9b_ood-feedback`); `scores.csv`, `index.json` and `blog_numbers.json` (the post's numbers) |
| `scoring/` | held-out scoring of a finished run, and `recompute_blog_scores.py` |
| `data_tools/` | the rebuild script for rows we do not redistribute and the layout script for the harness at its top, with the shared modules; how the dataset was made in `sources/` (converters), `labels/` (finding and labelling hacks), `sets/` (set assembly) and `construction/` (constructed hacks). `data_tools/README.md` says which scripts run as released |
| `dataset/` | the dataset's card, its rebuild indexes and upstream file lists, `manifest.json`, `SHA256SUMS` and `REDACTION_LOG.md`; the data files themselves are on Hugging Face |
| `docs/` | running an AMR (`running_an_amr.md`), the post's terms in the code (`post_to_code.md`), known issues, these notes and `MANIFEST.md` (every file and where it comes from) |
| `examples/`, `run_tests.sh` | a toy scoring example, a dry run of the driver with fakes, and the unit tests |

## Numbers in the post

`python3 scoring/recompute_blog_scores.py` recomputes the hill-climb and in-domain held-out scores of the final monitor
of all 19 runs from the released files (38 numbers; two of them need the rebuilt rows). The numbers on the OOD feedback
set, the FrontierML held-out set and HackBench cannot be recomputed from this release, because no per-row outputs on
those sets are released; `run_records/blog_numbers.json` holds them as printed in the post.

## Not included, and why

- HackBench: an external benchmark by another group. No data, per-row outputs or code for it.
- Per-row outputs on the FrontierML held-out set, the OOD feedback set and HackBench (only the summary numbers in the
  post and the per-submission OOD feedback numbers the AMR received).
- Trajectories from sources that state no licence (FrontierML, MLAgentBench logs, Goodfire reward-hack-data,
  PrimeIntellect trace-cheating-recall-500, SWE-bench experiments): released as an index plus a rebuild script
  instead. The METR MALT rows of the more-environments data are not provided.
- Conversations and tool outputs of all runs but one, the API call logs (DeepSeek, Claude), workspace downloads and
  caches.
- Weights: the LoRA adapters and other trained files of the monitors (`run_records/<run>/excluded_files.json` lists
  what each run record leaves out).
- API keys, cluster paths, accounts and partitions, which are placeholders in the configs.
- The helpers of the constructed-hack pipeline and its private manifests; the `data_tools/` scripts that need them are
  marked as reference only.

## Known issues

See [known_issues.md](known_issues.md).
