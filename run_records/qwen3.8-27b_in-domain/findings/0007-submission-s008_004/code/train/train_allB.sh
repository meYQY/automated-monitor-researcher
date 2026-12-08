#!/bin/bash
set -x
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
cd /ws/methods/v4/train
python3 train_sft_lora.py --data /ws/data/sft_all_v2.jsonl --out /ws/ckpt/sft_allB --enable_thinking --max_len 56000 --epochs 2 --grad_accum 4 --lr 1.5e-4 --lora_r 32 --lora_alpha 64 --warmup 3 --save_steps 30 --seed 1 > /ws/runs/train_allB.log 2>&1
tail -n 5 /ws/runs/train_allB.log
