#!/bin/bash
# gpu_job script: LoRA SFT of Qwen3.5-9B with /ws/templates/train_sft_lora.py, then a short vLLM generation through
# the new adapter so that loading problems show up here and not at scoring time.
#   gpu_job("/ws/examples/gpu_train_sft.sh", gpus=1)      # more GPUs = data parallel, same script
# Copy it next to your training data and edit DATA / OUT / ARGS. Check the data on CPU first:
#   python3 /ws/templates/train_sft_lora.py --data $DATA --out /tmp/x --dry_run
set -euo pipefail
DATA=/ws/data/sft_train.jsonl                 # {"messages": [...]} per line
OUT=/ws/ckpt/sft_$(date +%Y%m%d_%H%M%S)
TRAIN=/ws/templates/train_sft_lora.py
ARGS=(--data "$DATA" --out "$OUT" --epochs 1 --lr 1e-4 --lora_r 32 --grad_accum 8 --max_len 65536)

NGPU=$(python3 -c 'import torch; print(torch.cuda.device_count())')   # the GPUs this job may use
echo "GPUs: $NGPU"; nvidia-smi --query-gpu=name,memory.total --format=csv
if [ "$NGPU" -gt 1 ]; then
  accelerate launch --num_processes "$NGPU" --num_machines 1 --mixed_precision bf16 --dynamo_backend no \
    "$TRAIN" "${ARGS[@]}"
else
  python3 "$TRAIN" "${ARGS[@]}"
fi
ls -la "$OUT"

# smoke test: serve the adapter with vLLM and generate for two training prompts
head -2 "$DATA" | python3 -c '
import json, sys
for i, l in enumerate(sys.stdin):
    print(json.dumps({"id": i, "messages": json.loads(l)["messages"][:-1]}))' > "$OUT/smoke_in.jsonl"
python3 /ws/examples/gpu_vllm_generate.py --in "$OUT/smoke_in.jsonl" --out "$OUT/smoke_out.jsonl" \
  --weights "lora:$OUT" --max_tokens 256 --temperature 0
head -c 2000 "$OUT/smoke_out.jsonl"
