# AMR brain (driver/)

The harness side of the AMR (the code calls it the "brain"): the Claude Sonnet 5.5 agent loop, every AMR tool, and the
background services. It runs as one CPU Slurm job that drives a network-less Apptainer sandbox, submits the AMR's GPU jobs and submissions, holds all
API keys, and self-resubmits so a 48-hour run spans several jobs.

## Layout

```
driver/
  config.example.yaml   run config: fills the briefing {{PLACEHOLDERS}} and drives everything
  briefing.py           render the AMR's system prompt from the template + config
  blocklist.py          the one deny/flag list (PostTrainBench / rewardhacking.io / METR MALT)
  amr_secrets.py        read keys from the secrets dir (never logged, never bound into a container)
  logs.py               append-only JSONL logs with fsync
  state.py              durable run state (run clock, iteration, budgets, registries); atomic + resumable
  budget.py             DeepSeek $, GPU H200-h, Anthropic $, run clock
  net.py                fetch() + hf_download() (blocklist, silent 404s, previews)
  deepseek.py           brain-side DeepSeek V4.1 Flash client (budget + rule-2 audit log)
  slurm.py              sbatch/sacct/scancel wrapper (injectable; FakeSlurm in tests)
  gpu.py                gpu_job / job_status / job_logs / job_cancel + GPU accounting
  sandbox.py            persistent sandbox (ApptainerSandbox) + LocalSandbox for tests; bash + text-editor tools
  wsfs.py               symlink-safe host-side reads/writes under /ws (MEMORY.md, job logs, attachments, downloads,
                        tool outputs, the DeepSeek queue)
  findings.py           share_finding() + the findings forum / INDEX.md
  leaderboard.py        get_leaderboard() + the /ws/leaderboard.md mirror
  submissions.py        submit() / submission_status() (format check, freezing, evaluator CLIs, publishing)
  tools.py              tool schemas the AMR sees + the dispatcher
  agent.py              the Sonnet 5.5 agent loop (one iteration = one conversation)
  brain.py              run control: iterations, resume, budgets, shutdown
  brain.sbatch          the self-resubmitting CPU job
  tests/                LocalSandbox + FakeSlurm + a scripted fake Anthropic client; no real APIs
```

The in-sandbox client side (what the AMR's own code imports) lives in `../lib/amr_tools/`: `deepseek_chat` /
`deepseek_batch`, the `deepseek_shim` OpenAI endpoint, and the `editor` helper. `driver/` is never bound into a
container, so the AMR cannot read the blocklist or logging code.

## Host venv

```bash
python3 -m venv $ROOT/venv
$ROOT/venv/bin/pip install anthropic requests huggingface_hub pyyaml pypdf beautifulsoup4
```

`anthropic` is needed for the agent loop; `huggingface_hub` for `hf_download`; `pyyaml` for config; `pypdf` for PDF
previews in `fetch` (optional — text/HTML previews work without it). `requests`/`beautifulsoup4` are conveniences; the
net tools themselves use only the standard library.

## Secrets

Files in `secrets_dir` (0700), read only by the brain, never logged, never passed into any container:

- `anthropic_key`  — required (the agent loop)
- `deepseek_key`   — required (DeepSeek)
- `amr_hf_token`   — optional; the ONLY HF token `hf_download` may use. Leave it absent to download anonymously (as the
  post's runs did). Never a personal gated token.

## Launch a run

Paths below are relative to the repository root.

1. Copy and edit a config (the example is the post's 9B in-domain setting; `configs/runs/` holds every run's):

   ```bash
   cp harness/driver/config.example.yaml my_config.yaml
   # set run_id, root, sif, model_dir, harness_dir, secrets_dir, host_python, devtrain_dir, devval_dir, the accounts
   # and partitions; briefing_template points at a template in configs/runs/<run>/
   ```

2. Compose the run's harness and render the briefing (fails loudly if a placeholder is unfilled):

   ```bash
   python3 harness/tools/compose.py --config my_config.yaml --out $ROOT/harness
   python3 $ROOT/harness/driver/briefing.py --config my_config.yaml
   ```

3. Launch (preflight, `/ws`, the rendered briefing, then the first brain job):

   ```bash
   bash $ROOT/harness/driver/launch_run.sh my_config.yaml
   ```

   `launch_run.sh` passes the config's `cpu_cores` / `ram_gb` and partition to `sbatch $ROOT/harness/driver/brain.sbatch`.

   `brain.sbatch` queues its own `--dependency=afterany` successor up front, so a crash, preemption or time-limit hit is
   picked up by the next job, which resumes from `state.json`. The successor no-ops once `runs/<run_id>/DONE` exists,
   and the chain stops after `AMR_MAX_BRAIN_JOBS` (default 30) jobs so a brain that crashes at startup cannot resubmit
   forever. The config is parsed with `AMR_PY` (default `python3`, which needs PyYAML); the run then uses the config's
   `host_python`.

A single iteration for a smoke test (no resubmission):

```bash
$ROOT/venv/bin/python $ROOT/harness/driver/brain.py --config $ROOT/runs/<run_id>/config.yaml --once
```

## Model and API notes (Claude Sonnet 5.5)

- `claude-sonnet-5-5`, adaptive thinking (cannot be disabled), `output_config.effort` from config (`xhigh` in the post's
  runs), `max_tokens` from config (128000 in the post's runs), no `temperature`/`top_p`, no forced `tool_choice`.
- History is append-only and thinking blocks are passed back unchanged (preserved thinking). Harness notices are
  mid-conversation `role: "system"` messages placed only right after a user turn (held across a `pause_turn`), never
  edits to earlier turns.
- A `refusal` turn is never echoed and its tool calls never run; tool calls cut off at `max_tokens` are answered with an
  error instead of being run; after a mid-output fallback, blocks before the last `fallback` block are dropped.
- Cost = sum over `usage.iterations` (compaction / fallback attempts are not in the top-level counts) + web-search fees.
  API errors are retried for up to `api_retry_minutes` so a short outage does not end the iteration.
- Server-side compaction (beta `compact-2026-01-12`, trigger `compaction_trigger_tokens`) so long iterations never
  overflow context. Prompt caching: an explicit breakpoint on the (stable) briefing system prompt plus automatic
  caching of the conversation tail. Server-side refusal fallback (`fallbacks: "default"`); every fallback event is
  logged to `events.jsonl`.

## Logs

Append-only JSONL under `runs/<run_id>/logs/` (`api`, `tools`, `net`, `flags`, `deepseek`, `gpu_jobs`, `submissions`,
`budget`, `events`), flushed and fsync'd. `api.jsonl` holds the full transcript: every message appended to the
conversation (`action: "message"`), plus usage and $ per response. GPU-job sbatch files and `slurm.out` live in
`runs/<run_id>/gpu_jobs/<id>/` (never in /ws); the job's own output goes to `/ws/jobs/<id>/log.txt`, redirected inside
the container. A service rsyncs them to `log_sync_dest` every 15 minutes if set. Secrets are
never written to a log.

## Tests

No real Anthropic, DeepSeek, Slurm or Apptainer:

```bash
./run_tests.sh                                  # from the repository root: every group
python3 -m pytest harness/driver/tests -q      # this directory's tests only
```

They cover tool dispatch and parallel tool results in one message, bash-output truncation, the blocklist (404
indistinguishable from a real miss, flags recorded), the submission format check and freezing (symlink escape
rejected), GPU budget/concurrency validation, the DeepSeek file-queue round trip against a fake endpoint, iteration end
on submit / end_iteration / time, state save-and-restore, and briefing rendering.
