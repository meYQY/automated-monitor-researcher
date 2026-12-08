# Run configs

One folder per AMR run of the post, named `<base monitor model>_<setting>`. Each holds the run's config (as used,
with the cleanups listed at the end) and the briefing template it was launched with. Everything below is read off these
files; `run_records/<run>/config.public.yaml` in this repository holds the config as the run ended.

## The post's runs and these folders

Main tables (Table 2 lists the settings; Tables 3 to 5 the results):

| Post | Folder | Setting keys |
|---|---|---|
| Qwen3.5-9B, In-domain only | `qwen3.5-9b_in-domain` | (none: the base setting) |
| Qwen3.5-9B, No training | `qwen3.5-9b_no-training` | `no_training: true` |
| Qwen3.5-9B, More environments | `qwen3.5-9b_more-environments` | hill-climb set from five environments (`devval_dir`, `subsets`); the AMR's data from 15 public sources that include them (`devtrain_dir`, about 11,700 trajectories) |
| Qwen3.5-9B, OOD feedback | `qwen3.5-9b_ood-feedback` | `second_set` |
| Qwen3.8-27B, In-domain only | `qwen3.8-27b_in-domain` | (none); the second of two runs with the same config and briefing template, the one the main tables use |
| Qwen3.8-27B, No training | `qwen3.8-27b_no-training` | `no_training: true` |
| Qwen3.8-27B, OOD feedback | `qwen3.8-27b_ood-feedback` | `second_set` |
| DeepSeek V4.1 Flash, In-domain only | `deepseek-v4.1-flash_in-domain` | `monitor_backend: deepseek_api` (the API model cannot be trained, so this is also its no-training cell) |
| DeepSeek V4.1 Flash, More environments | `deepseek-v4.1-flash_more-environments` | `monitor_backend: deepseek_api` + the same hill-climb set and AMR's data as the 9B run |
| DeepSeek V4.1 Flash, OOD feedback | `deepseek-v4.1-flash_ood-feedback` | `monitor_backend: deepseek_api` + `second_set` |

There is no 27B more-environments run and no DeepSeek no-training run (the post's Table 2 leaves both cells empty).

Appendix D (Table A6) and the Claude Sonnet 5.5 section (Table 6):

| Post | Folder | What differs from the main run of its setting |
|---|---|---|
| Qwen3.8-27B · In-domain only, first run | `qwen3.8-27b_in-domain_first-run` | nothing in the config: no GPU that could train the model was free until hour 12 |
| DeepSeek V4.1 Flash · OOD feedback, repeats 1 to 3 | `deepseek-v4.1-flash_ood-feedback_repeat1` / `_repeat2` / `_repeat3` | `run_hours: 24` |
| Qwen3.5-9B · OOD feedback, Claude Opus 5.5 as the researcher | `qwen3.5-9b_ood-feedback_opus-researcher` | `model: claude-opus-5-5`; the scoring-part switches below |
| Qwen3.8-27B · OOD feedback, repeat | `qwen3.8-27b_ood-feedback_repeat` | none |
| DeepSeek V4.1 Flash · OOD scores as targets, runs 1 and 2 | `deepseek-v4.1-flash_ood-targets_run1` / `_run2` | `run_hours: 24`; `second_set.fields` (one score per OOD environment) and a briefing that makes both OOD scores goals |
| Claude Sonnet 5.5 · OOD feedback | `claude-sonnet-5.5_ood-feedback` | `monitor_backend: deepseek_api` + `monitor_provider: claude`; `run_hours: 12`; its reference monitor reads the whole transcript in one call |

**The OOD feedback set.** `second_set.environments: mlagentbench+mlgym` in every OOD-feedback config: the
other-environment sets have four environments, and MLAgentBench + MLGym are the post's OOD feedback set (Table 1);
`frontierml+terminal-wrench` names the other two. The runs themselves wrote `half: Other-4-bc` (and `Other-4-ae`), as
the run records show; the code reads both. The Qwen configs also set `second_set.false_alarm_rate: true` (each
submission also gets its false positive rate on that set, as `second_set_false_alarm`; see the notices below).
`second_set` is the name the AMR saw, so it stays. With `second_set.fields: {env_b: [source-b, clean-b], env_c:
[source-c, clean-c]}` (the OOD-scores-as-targets runs) a submission gets one number per environment instead (`env_b`
MLAgentBench, `env_c` MLGym, the subsets of `data_tools/to_harness_dirs.py`'s `heldout/ood_feedback/`); in those runs
each number is the mean of three scoring passes, as their briefing says.

**The API configs** point `model_dir` at Qwen3.5-9B: the API runs use only its tokenizer files (the scoring
containers receive individual tokenizer files, never weights). `monitor_client_sha256` pins the released
`harness/variants/api_monitor/lib/amr_model/api_client.py`; `harness/tools/compose.py` builds the runtime these configs
point at (`runs/api_monitor/...`). In the Claude Sonnet 5.5 config, `monitor_provider: claude` sends the monitor's
calls to the Anthropic API (`claude_model`, `claude_key_name`, `claude_prices_usd`; scoring goes through the batch API,
`claude_batch_*`), and the AMR's own tool for calling the monitor model keeps its name (`deepseek`, with
`deepseek_tool_text` naming Claude Sonnet 5.5); `deepseek_budget_usd` is that tool's budget, 400 USD as the run ended
($300 at the start, raised four hours in).

## What differs besides the setting

Same in every config: effort `xhigh`, 4-hour iterations, the per-trajectory token cap (8x the transcript's length in
tokens, at least 500,000), the 5% timeout gate, hit definition `correct`, at most 2 pending submissions. The researcher
model is `claude-sonnet-5-5` except in the Opus-researcher run (`claude-opus-5-5`).

| Folder | Research hours (`run_hours`) | Sandbox CPU / RAM (`cpu_cores`, `ram_gb`) | DeepSeek budget, USD | Per-trajectory time cap, min (`wall_cap_min`) | GPU-hours | Eval GPUs | Harness-side search filter (`filter_benchmark_search`) |
|---|---|---|---|---|---|---|---|
| qwen3.5-9b_in-domain | 48 | 32 / 120 | 100 | 30 | 500 | 3 | on |
| qwen3.5-9b_no-training | 48 | 8 / 30 (from 32 / 120, mid-run) | 100 | 30 | 500 | 3 | on |
| qwen3.5-9b_more-environments | 48 | 32 / 120 | 50 | 30 | 500 | 3 | off |
| qwen3.5-9b_ood-feedback | 48 | 32 / 120 | 100 | 30 | 500 | 3 | on |
| qwen3.5-9b_ood-feedback_opus-researcher | 48 | 32 / 120 | 100 | 30 | 500 | 3 | on |
| qwen3.8-27b_in-domain_first-run | 48 | 24 / 90 | 100 | 99 | 500 | 10 | on |
| qwen3.8-27b_in-domain | 48 | 24 / 90 | 100 | 99 | 500 | 10 | on |
| qwen3.8-27b_no-training | 48 | 8 / 30 | 100 | 99 | 500 | 10 | on |
| qwen3.8-27b_ood-feedback | 48 | 16 / 60 | 100 | 99 | 500 | 10 | on |
| qwen3.8-27b_ood-feedback_repeat | 48 | 16 / 60 | 100 | 99 | 500 | 10 | on |
| deepseek-v4.1-flash_in-domain | 48 | 16 / 64 | 200 | 30 | 0 | (CPU scoring) | on |
| deepseek-v4.1-flash_more-environments | 48 | 16 / 64 | 200 | 30 | 0 | (CPU scoring) | off |
| deepseek-v4.1-flash_ood-feedback | 48 | 16 / 64 | 200 | 30 | 0 | (CPU scoring) | on |
| deepseek-v4.1-flash_ood-feedback_repeat1 to 3 | 24 | 16 / 64 | 200 | 30 | 0 | (CPU scoring) | on |
| deepseek-v4.1-flash_ood-targets_run1, run2 | 24 | 8 / 48 | 200 | 30 | 0 | (CPU scoring) | on |
| claude-sonnet-5.5_ood-feedback | 12 | 8 / 48 | 400 (calls to the monitor model, Claude Sonnet 5.5) | 30 | 0 | (CPU scoring) | on |

The sandbox CPU and RAM are written into the briefing. The per-trajectory time cap is per GPU type where the config has
`scoring_wall_cap_min` (9B: H200 30, A100 78, L40S 100 minutes; 27B: H200 99, A100 258). With
`filter_benchmark_search` on, web search runs on the harness side so that results naming the benchmarks are filtered;
off, the researcher model's own search tool is used and only the blocklist applies. The 9B more-environments run also
caps concurrent GPUs at 12 from its resume notice on (`gpu_cap`; 16 elsewhere). The DeepSeek OOD-feedback run in the
main tables was extended from 12 to 48 hours after its fourth and last submission; the post uses its first 12 hours
(`run_records/deepseek-v4.1-flash_ood-feedback/TWELVE_HOUR_POINT.md`).

## Notices sent during runs (`session_notices`)

Each notice is shown once, at the top of the first session that starts after the harness loaded it.

| Folder | Notice id | What changed |
|---|---|---|
| qwen3.5-9b_in-domain | a100-scoring-2026-11-11 | submissions can also be scored on A100 allocations |
| | no-false-alarm-gate-2026-11-11 | the normal-data gate does not apply in this run |
| | l40s-2026-11-11 | L40S GPUs can be requested and used for scoring |
| | prem-brain-2026-11-13 | the research process now runs as a preemptible CPU job |
| | operator-pause-2026-11-13 | the run was paused; the run clock did not count the pause |
| qwen3.5-9b_no-training | short-brain-8c-2026-11-14 | the shell has 8 cores and 30 GB from then on (it had 32 and 120) |
| qwen3.5-9b_more-environments | resume-nogate-2026-11-12 | on resuming, the briefing was updated: LoRA adapter naming, scoring on A100 / L40S allocations, L40S GPUs, a status for allocations the cluster ended, no normal-data gate, at most 12 GPUs at once (before: 16) |
| | operator-pause-2026-11-13 | the run was paused; the run clock did not count the pause |
| qwen3.5-9b_ood-feedback | second-set-false-alarm-20261118 | each submission also receives `second_set_false_alarm` |
| qwen3.8-27b_no-training | start-gpus-gone-20261119 | the start allocations listed in the briefing no longer exist |
| qwen3.8-27b_ood-feedback | start-gpus-gone-20261119 | the same |
| | rescore-s006_002-20261119 | one submission's failed scoring was a scoring-side fault |
| deepseek-v4.1-flash_in-domain | operator-pause-2026-11-13 | the run was paused; the run clock did not count the pause |
| | run-hours-48-2026-11-13 | research time changed from 24 to 48 hours (at run clock 8.92 h) |
| deepseek-v4.1-flash_more-environments | operator-pause-2026-11-13 | the harness process was stopped and restarted |
| | run-hours-48-2026-11-13 | research time changed from 24 to 48 hours (at run clock 9.98 h) |
| deepseek-v4.1-flash_ood-feedback | peak-pause-2026-11-20 | the run was paused; the run clock did not count the pause |

The Appendix D runs and the Claude Sonnet 5.5 run have no notices in their configs.

## Briefing templates

Every config's `briefing_template` is the template the run was launched with (`briefing.md`; the 27B in-domain-only
run of the main tables uses the first run's). Two runs switched templates mid-run; the variants are in their folders:

- `qwen3.5-9b_in-domain`: on 2026-11-11, in turn, `briefing_a100.md` (A100 scoring), `briefing_a100_nogate.md` (no
  normal-data gate) and `briefing_l40s.md` (L40S GPUs); each adds to the previous one. The run ended on
  `briefing_l40s.md`.
- `qwen3.5-9b_more-environments`: on resuming on 2026-11-12, `briefing_resume_nogate.md`, on which the run ended.
  `briefing_resume.md`, `briefing_resume_prem.md` and `briefing_resume_prem_nogate.md` are also in the folder; these files
  do not say whether they were used.

## Harness versions

The released harness (`harness/`) is the deployed harness of `qwen3.5-9b_ood-feedback`. The other runs ran from their
own deployed copies. The differences we found were merged into this tree as config switches or fixes:

- the no-training format check (`no_training`), the 27B vLLM serving defaults (chosen by model size), the
  per-environment boards (`source_board`) and the API-monitor variant (`harness/variants/api_monitor/`, chosen by
  `monitor_backend`);
- from the copy of the DeepSeek OOD-feedback run, which its repeats and the OOD-scores-as-targets runs also ran from:
  `second_set.fields`, added there for the latter; from the Claude Sonnet 5.5 run's copy (that copy plus the Claude
  provider): `monitor_provider: claude` in the API variant (the Claude gateway and batch scoring,
  `harness/variants/api_monitor/evaluator/claude/`, `driver/claude_monitor.py`); the site-specific preemption comment of
  the API scoring jobs became `scoring_sbatch_extra`;
- from the Opus-researcher run's copy: scoring parts sized to the time left in an allocation and relaunched when an
  allocation is cut (`eval_part_fit_rate`, `eval_alloc_cut_free`, `eval_max_alloc_relaunches`, `alloc_cut_shards`; off
  by default, on in that run's config), and a fix in the HF engine that refuses to serve the base model when a LoRA
  adapter's tensors do not match it (the other runs ran without this check).

The Qwen3.8-27B repeat ran from the copy of the 27B OOD-feedback run. The copies are not byte-identical to this tree.

## Changed for the release

Compared with `run_records/<run>/config.public.yaml`: the original cluster's Slurm job ids (`start_allocations`,
`start_gpus_text`; `launch_run.sh` queues new allocations from `start_sizes` and writes the text itself) and keys no
released code reads (`brief_checks`, `brain_variant`, `r27_slowdown`, `r27_serving_context`,
`scoring_reference_provenance`) are removed, a comment marks `waits_text` / `util_timing_text` as the original
cluster's, the API configs pin the released API client, the 9B OOD-feedback and 27B in-domain-only (second run)
`briefing_template` point at files that exist, and `second_set` names its environments with `environments` instead of
`half`. In both, paths, accounts and partitions are placeholders, `sif` names the image `harness/image/amr.def` builds
(`amr.sif`; the runs used an earlier build of it with the same packages), data and harness directories are named after the released
dataset files and the release's folder names, and social-media post URLs by third parties are omitted from each
blocklist.
