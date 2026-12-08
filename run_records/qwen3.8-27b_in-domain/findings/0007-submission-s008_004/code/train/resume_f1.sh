#!/bin/bash
# dual OOF fold-1 adapter resumed from step 60 of 119
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
cd /ws/methods/v5/train
python3 train_sft_lora2.py --data /ws/data/sft4_f1.jsonl --out /ws/ckpt/sft4_f1 --enable_thinking --max_len 56000 --epochs 1 --grad_accum 4 --lr 2e-4 --lora_r 32 --lora_alpha 64 --warmup 3 --save_steps 20 --seed 1 --resume /ws/ckpt/sft4_f1_ck60_bak > /ws/runs/train4_f1_r2.log 2>&1
tail -n 3 /ws/runs/train4_f1_r2.log | tr '\r' '\n' | tail -3
