#!/bin/bash
set -x
cd /ws/methods/dev1
nvidia-smi --query-gpu=name,memory.used,memory.total --format=csv
OUT=/ws/ckpt/sftA
mkdir -p /ws/ckpt
python3 train/train_sft_lora.py --data /ws/data/sft_train_A.jsonl --out $OUT --epochs 1 --lr 1e-4 --lora_r 32 --lora_alpha 64 --grad_accum 4 --max_len 66000 --warmup 3 --save_steps 8 || \
python3 train/train_sft_lora.py --data /ws/data/sft_train_A.jsonl --out $OUT --epochs 1 --lr 1e-4 --lora_r 32 --lora_alpha 64 --grad_accum 4 --max_len 46000 --warmup 3 --save_steps 8
ls -la $OUT
python3 qwen_runner.py --data /ws/data/dev_hold.jsonl --out /ws/runs/qwen_sftA_hold.jsonl --K 8 --conc 4 --weights lora:$OUT --cfg '{"thinking": false, "max_new_tokens": 1500, "temperature": 0.7, "top_p": 0.8, "top_k": 20, "presence_penalty": 0.0}'
