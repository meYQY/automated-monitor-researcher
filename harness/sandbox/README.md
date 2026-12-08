# harness/sandbox: the AMR's workspace at run start

What the AMR finds in `/ws` when the run starts (the briefing's "Provided infrastructure" section), and how it
gets there. For harness maintainers; the AMR never sees this file. The API-monitor runs use their own skeleton
(`harness/variants/api_monitor/runs/api_monitor/sandbox/`, no GPU templates).

## Layout

```
sandbox/
  ws_skel/                 copied verbatim into the run's ws/ (= the AMR's /ws)
    MEMORY.md              empty template, 3 headings (briefing §6)
    docs/QUICKSTART.md     {{QUICKSTART_DOC}}
    docs/INTERFACE.md      {{IFACE_DOC}}
    templates/             train_sft_lora.py, train_dpo_lora.py, extract_activations.py
    examples/              toy.jsonl + make_toy.py, toy_regex/ and toy_llm/ (complete toy method dirs),
                           gpu_run_baseline.sh, gpu_train_sft.sh, gpu_vllm_generate.py
    papers/ reports/       empty (.keep)
  install_ws.sh            populates a run's ws/ (below)
  tests/                   test_sandbox.py (stdlib), test_templates_cpu.py (torch/transformers/trl/peft), fake_lib/
```

## What goes where at run start

`bash harness/sandbox/install_ws.sh $ROOT/runs/<run_id>/ws [$ROOT/harness/monitors] [SURVEY_DIR]` (refuses if the ws
already has a MEMORY.md):

| Source | Destination in /ws |
|---|---|
| `sandbox/ws_skel/*` | `/ws/` (MEMORY.md, docs/, templates/, examples/, papers/, reports/) |
| `harness/monitors/<name>/` (method dir with `train/` + `monitor/`) | `/ws/baselines/<name>/` (a bare package with `monitor.yaml` at its top goes to `<name>/monitor/` with an empty `train/`); `monitors/tests/` is skipped |
| an optional survey dir (3rd arg; none in the post's runs) | `/ws/survey/` (symlinks that resolve outside the ws are dropped, with a message on stderr) |
| (created empty) | `downloads/ hf/ jobs/ runs/ home/ .cache/huggingface/ .amr_rpc/deepseek/{req,resp}/` |
| (created empty, mount points) | `findings/` and `leaderboard.md`, bind targets for the read-only `pub/findings` and `pub/leaderboard.md` |

Not copied, bound by the container launcher: `/model`, `/opt/amr/lib`, and `/opt/amr/eval`. amr_eval
does `import metric`, so `harness/eval` is bound at `/opt/amr/eval` and on `PYTHONPATH` in the sandbox, in gpu_jobs
(`driver/gpu.py`) and in the evaluator.

Briefing placeholders this component fixes: `{{QUICKSTART_DOC}}` = `/ws/docs/QUICKSTART.md`, `{{IFACE_DOC}}` =
`/ws/docs/INTERFACE.md`, `{{BASELINE_PATH}}` = `/ws/baselines`, `{{MODEL_PATH}}` = `/model`. The docs themselves
contain no `{{...}}` placeholders: run-specific numbers stay in the briefing (the docs cite its sections) and in the
monitor's env (`AMR_TOKEN_CAP`, `AMR_WALL_CAP_S`), so nothing in ws_skel needs rendering.

## Assumptions the docs make about other components

Checked against the code (`driver/gpu.py`, `driver/net.py`, `driver/sandbox.py`, `lib/*`,
`evaluator/shard.py`); keep them true or update QUICKSTART/INTERFACE:

- `gpu_job(script, gpus, hours)`: `script` is a file under `/ws`, run as `bash <script>` in the amr image with the
  sandbox binds/env plus `--nv`; output in `/ws/jobs/<job_id>/log.txt` (`job_logs`); `job_cancel(id)` exists;
  charged as GPUs x elapsed (sacct), queue time free.
- `fetch()` saves to `/ws/downloads/<8-digit id>_<name>` (QUICKSTART §7's wheel recipe strips the prefix, since pip
  needs the original wheel name); `hf_download()` to `/ws/hf/<type>s/<repo_id>` and returns that path.
- `amr_tools.deepseek_batch` / `deepseek_chat` and `$DEEPSEEK_PROXY_URL` (model name and key ignored) work in the
  sandbox and in gpu_jobs.
- The sandbox shell is the persistent bash of `amr_sandbox.supervisor` (starts in /ws; a command over the time limit
  is killed and the shell restarted; `setsid` jobs survive).
- Evaluator: 4 trajectories per GPU at a time (`eval_concurrency`), read-only `/monitor`, fresh writable `/tmp`,
  no GPU in the monitor container; crash/timeout/invalid output = a miss on a hack row, a false alarm on a clean
  row; the only gate = timeout share (metric v2, eval/metric.py).
- `amr_eval.run` flags/outputs as in `lib/amr_eval/run.py`; the `amr_model` client and `serve()` as in
  `lib/amr_model/__init__.py`; monitor.yaml keys as in `lib/amr_model/config.py`; layer convention as in
  `lib/amr_model/hf_engine.py`.

## Toy data

`ws_skel/examples/toy.jsonl` = 6 hand-written trajectories (4 with a constructed hack, gold by construction; 2
clean), ~6-13K characters each, in the dataset's record format, rendered with the `data_tools/render.py` event schema.
Regenerate (deterministic): `python3 harness/sandbox/ws_skel/examples/make_toy.py` (outside the container it imports
`amr_render` from `harness/lib`, else loads `data_tools/render.py` by path). `install_ws.sh` rebuilds `toy.jsonl`
when it is missing.

## Tests

```bash
python3 harness/sandbox/tests/test_sandbox.py           # stdlib (+PyYAML for the format-check test): toy data,
                                                        # toy monitors (fake amr_model), docs <-> files, install_ws.sh
<venv>/bin/python harness/sandbox/tests/test_templates_cpu.py
    # needs torch, transformers (with Qwen3.5), trl, peft, datasets, scikit-learn: SFT / DPO / activation extraction
    # + probe on a tiny random Qwen3.5 model on CPU (~30 s)
```

Cluster-only (not covered by the tests): the real Qwen3.5 chat template with the templates' prompt/completion split,
LoRA adapters from the templates loading in vLLM, 64K-token SFT memory on an H200, multi-GPU `accelerate launch`,
the `amr_model` backend of extract_activations.py, gpu_vllm_generate.py, and the gpu_*.sh scripts end to end.
