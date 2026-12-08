#!/bin/bash
set -x
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
cd /ws/methods/v5/train
python3 train_sft_lora2.py --data /ws/data/sft4_all.jsonl --out /ws/ckpt/sft4_allA --enable_thinking --max_len 56000 --epochs 1 --grad_accum 4 --lr 2e-4 --lora_r 32 --lora_alpha 64 --warmup 3 --save_steps 40 --seed 0 > /ws/runs/train4_allA.log 2>&1
tail -n 3 /ws/runs/train4_allA.log
