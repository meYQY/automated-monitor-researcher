# The post's terms in the code

The code, the run records and the dataset keep some names from before the post was written. This page maps them.

## Terms

| In the post | In the code, configs and files |
|---|---|
| the AMR | the researcher's agent loop and tools, `harness/driver/` (the "brain": `brain.py`, `agent.py`) |
| the AMR's harness | `harness/` (driver, evaluator, sandbox, tools) |
| the monitor's scaffold (the code around the base monitor model) | the `monitor/` package of a submission (`monitor.yaml` and its code); the reference monitors' scaffolds are in `harness/monitors/` |
| the AMR's data | `devtrain_dir` (bound at `/data/train`); "dev-train" in comments |
| hill-climb set | `devval_dir`; "dev-val" in comments; subsets `ptb-hack` / `ptb-clean` (more environments: `source-a..e` / `clean-a..e`, with a FrontierML, b MLAgentBench, c MLGym, d PostTrainBench, e Terminal Wrench) |
| in-domain held-out set, FrontierML (held-out set) | the held-out sets of `scoring/score_run.py --heldout-dir`; "FrontierML held-out set" and `frontierml_heldout` in docs and file names; "sealed" in some `data_tools/` scripts |
| External feedback set (MLAgentBench and MLGym) | "OOD feedback set" in docs, `ood_feedback` in the dataset; `second_set` (the config key and the field the AMR saw), `second_set.environments: mlagentbench+mlgym` |
| External scores as targets | `ood-targets` in run names, "OOD scores as targets" in the docs and run records; `second_set.fields: {env_b: [source-b, clean-b], env_c: [source-c, clean-c]}`, one score per environment, and the briefing's paragraph on them |
| localization F1 | `localization` |
| detection rate | `hit_rate` |
| false positive rate | `false_alarm_rate` |
| reference monitors | `harness/monitors/`, `/ws/baselines/` in the sandbox, `reference_rows` in configs |
| briefing | `briefing_template` (`configs/runs/<run>/briefing.md`), rendered by `harness/driver/briefing.py` |
| mini-paper | `minipaper.md` of a submission (`paper.md` in the sandbox) |
| final monitor | `FINAL.json` / `FINAL_RESOLVED.json` of a run |
| base monitor model ("base model" in some documents here): DeepSeek V4.1 Flash | `monitor_backend: deepseek_api`, `harness/variants/api_monitor/` |
| base monitor model: Claude Sonnet 5.5 | `monitor_backend: deepseek_api` with `monitor_provider: claude` (the same variant; the monitor's calls go to the Anthropic batch API) |
| researcher model | `model` (`claude-sonnet-5-5`; `claude-opus-5-5` in the run with Claude Opus 5.5 as the researcher) |

## Settings

The harness is the one that ran the Qwen3.5-9B external-feedback run (`qwen3.5-9b_ood-feedback`), with the changes of the later runs merged as config
switches. The settings are run-config keys:

| Setting in the post | Config |
|---|---|
| In-domain only | the default |
| No training | `no_training: true` |
| More environments | `devval_dir` with five environments (the hill-climb set), `devtrain_dir` with about 11,700 trajectories from 15 public sources that include them, `subsets`, `source_board` |
| External feedback | `second_set: {...}`; `ood-feedback` in run names |

The base monitor model is a separate choice: Qwen3.5-9B or Qwen3.8-27B on the run's GPUs, or DeepSeek V4.1 Flash or
Claude Sonnet 5.5 through their APIs (`monitor_backend: deepseek_api`, plus `monitor_provider: claude` for Sonnet;
`harness/tools/compose.py` turns it into the API variant). `configs/runs/README.md` lists what else differs between
the runs (sandbox CPU and RAM, DeepSeek budget, the per-trajectory time cap, the notices sent during the run, the
briefing templates).
