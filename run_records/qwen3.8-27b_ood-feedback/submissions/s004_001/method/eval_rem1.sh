#!/bin/bash
set -uo pipefail
MON=/ws/methods/hyb_think/monitor
OUT=/ws/runs/hybthink_rem1_$(date +%Y%m%d_%H%M%S)
mkdir -p "$OUT"
LEX_OOF_DIR=/ws/lexmodels/oof python3 -m amr_eval.run --monitor "$MON" --data /ws/data/think_rem1.jsonl --out "$OUT" --concurrency 6 --token-cap-k 8 --token-cap-floor 500000 --wall-cap-min 90
echo "outputs in $OUT"
