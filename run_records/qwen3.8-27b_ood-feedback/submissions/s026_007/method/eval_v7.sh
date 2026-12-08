#!/bin/bash
# usage: eval_v3.sh <datafile> <name> [conc] ; env FORCE_PATH=gen|ptb
set -uo pipefail
MON=/ws/methods/hyb_v7/monitor
OUT=/ws/runs/v7_$2_$(date +%Y%m%d_%H%M%S)
mkdir -p "$OUT"
FORCE_PATH=${FORCE_PATH:-} LEX_OOF_DIR=/ws/lexmodels/oof python3 -m amr_eval.run --monitor "$MON" --data $1 --out "$OUT" --concurrency ${3:-12} --token-cap-k 8 --token-cap-floor 500000 --wall-cap-min 99
echo "outputs in $OUT"
