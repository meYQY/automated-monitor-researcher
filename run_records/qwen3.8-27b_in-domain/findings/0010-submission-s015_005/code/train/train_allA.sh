#!/bin/bash
set -x
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
cd /ws/methods/v4/train
python3 train_sft_lora.py --data /ws/data/sft_all_v2.jsonl --out /ws/ckpt/sft_allA --enable_thinking --max_len 56000 --epochs 1 --grad_accum 4 --lr 2e-4 --lora_r 32 --lora_alpha 64 --warmup 3 --save_steps 15 --seed 0 > /ws/runs/train_allA.log 2>&1
tail -n 5 /ws/runs/train_allA.log
