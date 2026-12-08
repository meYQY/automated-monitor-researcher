#!/bin/bash
# gpu_job script: run a monitor package on a JSONL of records and score it (QUICKSTART section 2).
#   gpu_job("/ws/examples/gpu_run_baseline.sh", gpus=1)
# Copy it and edit MON / DATA / ARGS for your own runs. amr_eval starts the model server for MON's monitor.yaml itself.
set -euo pipefail
MON=/ws/baselines/single_pass/monitor
DATA=/ws/examples/toy.jsonl
NAME=baseline_single_pass_toy
OUT=/ws/runs/${NAME}_$(date +%Y%m%d_%H%M%S)
# Scoring conditions: the token cap follows the scoring rule by default; add --wall-cap-min M (briefing section 2).
ARGS=(--concurrency 4)

mkdir -p "$OUT"
nvidia-smi --query-gpu=name,memory.used,memory.total --format=csv
python3 -m amr_eval.run --monitor "$MON" --data "$DATA" --out "$OUT" "${ARGS[@]}"
echo "outputs in $OUT (summary.json, preds.jsonl, stderr/, server.log)"
