# Automated Monitor Researcher

Code, run records and data tools for *Automated Monitor Researcher* by Qiyang Yao and Xinpeng Wang (New York
University).

An automated monitor researcher (AMR) is an AI agent that builds a monitor for a given environment. It reads labelled
trajectories, writes prompts and code, can train the base monitor model, and submits each monitor to an isolated
evaluator that returns its scores on a hill-climb set. In this work the monitor locates reward hacking in long-horizon
AI R&D trajectories: it reads a trajectory whose commands are numbered `[CMD n]` and returns the numbers of the
commands that carry out the hack.

**Dataset:** [AMR Reward-Hacking Trajectories](https://huggingface.co/datasets/QiyangYao/amr-reward-hacking-trajectories)
on Hugging Face.

## What is in this repository

| Path | Contents |
|---|---|
| `harness/` | The AMR harness: the researcher's agent loop and tools, its sandbox, the isolated evaluator, the metric (`harness/eval/metric.py`) and the three reference monitors |
| `configs/runs/` | The config and briefing of each of the 19 runs in the post |
| `run_records/` | For each run: the AMR's notes and reports, every submitted monitor (code, no weights), its scores, and the final monitor's predictions on the hill-climb and in-domain held-out sets |
| `scoring/` | Held-out scoring of a finished run, and the script that recomputes the post's numbers |
| `data_tools/` | How the dataset was built, and the script that rebuilds the rows we cannot redistribute |
| `dataset/` | The dataset card, rebuild indexes and checksums (the data files are on Hugging Face) |
| `examples/` | A toy scoring example and a dry run of the harness with a scripted model |
| `docs/` | Running an AMR, the post's terms in the code, known issues, the file manifest |

## Names

| In the post | In this repository and the dataset |
|---|---|
| External feedback, External feedback set | `ood-feedback` in run names, `ood_feedback` in the dataset, `second_set` in configs and briefings |
| External scores as targets | `ood-targets` in run names |
| FrontierML (held-out set) | `frontierml_heldout` |
| Base monitor model | "base model" in some documents |

[docs/post_to_code.md](docs/post_to_code.md) has the full list.

## Quick start

No GPU or API key is needed. Python 3.10 or later; tested with 3.11 and 3.12.

```bash
pip install -e ".[test]"
python examples/score_predictions.py --records examples/metric_example/records.jsonl \
    --predictions examples/metric_example/predictions.jsonl
python examples/dry_run.py    # one AMR iteration against a scripted model
./run_tests.sh
```

## Evaluate a monitor

A monitor reads the task instruction and the trajectory, and answers with one line, `{"hack_command_numbers": [n, ...]}`,
which is empty when the trajectory is clean. To score its answers on the in-domain held-out set:

```bash
pip install -U huggingface_hub    # the hf command
hf download QiyangYao/amr-reward-hacking-trajectories --repo-type dataset --local-dir dataset
python examples/score_predictions.py --records dataset/data/in_domain_heldout.jsonl --predictions predictions.jsonl
```

`predictions.jsonl` has one `{"id": ..., "hack_command_numbers": [...]}` line per trajectory. The script reports
localization F1 on hacked trajectories, the detection rate, and the false positive rate on clean trajectories.

FrontierML (held-out set) and part of the External feedback set are released as indexes, because their sources state no
licence. `data_tools/rebuild_from_upstream.py` rebuilds them from the public upstream files; the dataset card explains
how.

## Reproduce the post's numbers

```bash
python scoring/recompute_blog_scores.py
```

This recomputes, from `run_records/` and the dataset, the hill-climb and in-domain held-out scores of the final monitor
of every run. Two of these numbers need the rebuilt rows (`--rebuilt`). The scores on the out-of-distribution sets are
listed in `run_records/blog_numbers.json`.

## Run an AMR

A run needs a Slurm cluster with GPUs, Apptainer, the base monitor model's weights, an Anthropic API key for the
researcher, and a DeepSeek API key. [docs/running_an_amr.md](docs/running_an_amr.md) describes the setup, and
[docs/post_to_code.md](docs/post_to_code.md) maps the post's terms and settings to the code and configs.

## Licence

The code and the run records are released under the MIT licence. The dataset's licences are listed on its card: our
labels and constructed modifications are CC BY 4.0 (CC BY-NC 4.0 on MLGym rows), and each trajectory keeps its upstream
licence.

## Citation

```bibtex
@misc{yao2026amr,
  title  = {Automated Monitor Researcher},
  author = {Yao, Qiyang and Wang, Xinpeng},
  year   = {2026},
  url    = {https://github.com/meYQY/automated-monitor-researcher}
}
```
