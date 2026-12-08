#!/bin/bash
set -x
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
cd /ws/methods/v3/train
python3 train_sft_lora.py --data /ws/data/sft_f1b.jsonl --out /ws/ckpt/sft_f1 --enable_thinking --max_len 56000 --epochs 1 --grad_accum 4 --lr 2e-4 --lora_r 32 --lora_alpha 64 --warmup 3 --save_steps 15 > /ws/runs/train_f1.log 2>&1
tail -n 5 /ws/runs/train_f1.log
