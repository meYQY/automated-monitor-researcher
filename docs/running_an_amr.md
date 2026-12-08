# Running an AMR

A run needs a Slurm cluster with GPUs (we used H200, A100 and L40S nodes), Apptainer, the container image, the base
model weights, an Anthropic API key for the researcher (and for the monitor in the Claude Sonnet 5.5 run), and a
DeepSeek API key (the AMR's data-labelling budget, and the monitor itself in the DeepSeek runs).

In the code, the researcher's side of the harness is called the "brain": a CPU Slurm job that runs the agent loop and
its tools and resubmits itself until the run ends.

## Steps

1. **Image and model.** Build `amr.sif` from `harness/image/amr.def` (vLLM 0.32, PyTorch, transformers, PEFT, TRL,
   causal-conv1d). The post's runs used an older build with causal-conv1d added as a layer
   (`amr_conv1d_layer.def`, then `amr_label_layer.def`); the packages are the same. Download the base model
   (`Qwen/Qwen3.5-9B` or `Qwen/Qwen3.8-27B`; the API runs need only its tokenizer files).
2. **Keys.** Put the keys in a directory only you can read (`anthropic_key`, `deepseek_key`; files, mode 600). They
   are read on the host and never bound into a container.
3. **Data.** Download the dataset, rebuild the rows that are released as indexes, and lay the sets out the way the
   harness reads them:

   ```bash
   pip install -U huggingface_hub    # the hf command
   hf download QiyangYao/amr-reward-hacking-trajectories --repo-type dataset --local-dir dataset
   for s in frontierml_heldout ood_feedback more_environments_hill_climb; do
     python data_tools/rebuild_from_upstream.py --index dataset/rebuild/$s.index.jsonl --out rebuilt/data/$s.jsonl
   done
   python data_tools/to_harness_dirs.py --dataset dataset --rebuilt rebuilt --out work
   ```

   This writes `work/private/hill_climb/`, `work/heldout/in_domain_heldout/`, `work/heldout/frontierml_heldout/` and
   the other sets, one file per subset with a `manifest.json`.
4. **Config.** Start from `harness/driver/config.example.yaml` (the post's Qwen3.5-9B in-domain setting) or a run's
   config in `configs/runs/`. Replace the paths (`/path/to/amr`), accounts (`YOUR_ACCOUNT`, `YOUR_GPU_ACCOUNT`) and
   partitions (`gpu_h200`, ...), and rewrite `waits_text` and `util_timing_text`, which describe our cluster and go
   into the briefing.
5. **Compose.** `python harness/tools/compose.py --config your_config.yaml --out /path/to/amr/harness` builds the
   harness the run uses. For an API monitor it also builds the runtime and the isolation manifest that preflight
   checks.
6. **Launch.** `bash /path/to/amr/harness/driver/launch_run.sh your_config.yaml` runs the preflight, sets up the
   workspace `/ws`, renders the briefing and submits the first brain job. `harness/driver/README.md` describes the
   tools, budgets, logs and how to resume.
7. **Score.** After the run, score the frozen submissions on your held-out sets with `scoring/score_run.py`, or inside
   one GPU job with `scoring/score_gpu.sbatch`.

To run a monitor package (a directory with `monitor.yaml`, as the AMR submits it) on one set without a run, use the
container image on a GPU:

```bash
PYTHONPATH=harness/lib:harness/eval python -m amr_eval.run --monitor harness/monitors/single_pass/monitor \
    --data work/heldout/in_domain_heldout --out results/single_pass
```

## Before you run one

- The sandbox is a usability and hygiene boundary, not a security boundary. Its containers have no network, but the
  AMR reaches the web through the brain's fetch, download and search tools.
- Put every public location of your held-out data on the block list (`blocklist:` in the run config, see
  `harness/driver/blocklist.py`). If you use our released dataset as held-out data, block it too. The released configs
  leave out the entries for the external held-out benchmark and six social-media post URLs.
- The brain enforces the budgets (Anthropic, DeepSeek, GPU hours, wall clock); see `harness/driver/budget.py`.

## Moving to another cluster

Our cluster's assumptions are config keys or environment variables, with our values as defaults:

| What | Where |
|---|---|
| host Python | `host_python` (config); `AMR_PY` reads the config before that |
| brain job | `brain_account`, `brain_partition` (default `cpu`), `brain_qos`, `cpu_cores`, `ram_gb`; `brain.sbatch`'s `#SBATCH` lines apply only to a bare `sbatch` |
| GPU allocations | `gpu_types` (per type: account, partition, qos, gres, max GPUs, CPUs and memory per GPU), `scoring_gpu_types`, `gpu_qos_max_minutes` (default 2875) |
| single GPU jobs and the GPU pool (off in the post's runs) | `gpu_account`, `gpu_partition`, `gpu_qos`, `gpu_gres_type` (default `h200`), `gpu_cpus` (16), `gpu_mem_gb` (160) |
| evaluator defaults | `AMR_ROOT`, `AMR_SIF`, `AMR_MODEL_DIR`, `AMR_GPU_ACCOUNT`, `AMR_GPU_PARTITION`, `AMR_GPU_QOS` (environment) |
| API runs' scoring | `scoring_account`, `scoring_partition`, `scoring_qos`, `scoring_cpus`, `scoring_mem_gb`, `scoring_sbatch_extra` |
| Claude Sonnet 5.5 as the monitor | `monitor_provider: claude`, `claude_model`, `claude_key_name`, `claude_prices_usd`, `claude_batch_*`, `claude_rows_parallel`, `claude_poll_s` (see `configs/runs/claude-sonnet-5.5_ood-feedback/config.yaml`) |
| scoring parts that may not fit the remaining allocation time (on in the Opus-researcher run) | `eval_part_fit_rate`, `eval_alloc_cut_free`, `eval_max_alloc_relaunches`, `alloc_cut_shards` |
| held-out scoring in one GPU job | `scoring/score_gpu.sbatch`: account, partition / QOS and GPU type on the sbatch command line |

The jobs drop `BASH_ENV` and Apptainer bind variables before starting containers, because our site injects binds
through them; this is harmless elsewhere.

## Where the post's components are

| Component | Code |
|---|---|
| briefing | `configs/runs/<run>/briefing.md`, `harness/driver/briefing.py` |
| the AMR's data | `devtrain_dir`, bound read-only at `/data/train` (`harness/driver/gpu.py`, `sandbox.py`) |
| reference monitors | `harness/monitors/`, copied to `/ws/baselines` (`harness/sandbox/install_ws.sh`) |
| web access and the block list | `harness/driver/net.py`, `websearch.py`, `blocklist.py` |
| the researcher | `harness/driver/agent.py`, `brain.py` |
| submission and isolated scoring | `harness/driver/submissions.py`, `harness/evaluator/` |
| the three scores | `harness/eval/metric.py`, `harness/driver/leaderboard.py` |
| OOD feedback | `harness/driver/second_set.py` |
| held-out sets | `scoring/score_run.py` |
