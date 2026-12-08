#!/bin/bash
set -uo pipefail
MON=/ws/methods/hyb_think/monitor
NAME=hybthink_local
OUT=/ws/runs/${NAME}_$(date +%Y%m%d_%H%M%S)
mkdir -p "$OUT"
LEX_OOF_DIR=/ws/lexmodels/oof python3 -m amr_eval.run --monitor "$MON" --data /ws/data/local_sub20.jsonl --out "$OUT" --concurrency 3 --token-cap-k 8 --token-cap-floor 500000 --wall-cap-min 60
echo "outputs in $OUT"
