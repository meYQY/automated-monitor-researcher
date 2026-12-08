#!/bin/bash
# 2-GPU job: GPU0 = dualA resumed from step 40; GPU1 = dual OOF fold-1 adapter resumed from step 30
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
cd /ws/methods/v5/train
CUDA_VISIBLE_DEVICES=0 python3 train_sft_lora2.py --data /ws/data/sft4_all.jsonl --out /ws/ckpt/sft4_allA --enable_thinking --max_len 56000 --epochs 1 --grad_accum 4 --lr 2e-4 --lora_r 32 --lora_alpha 64 --warmup 3 --save_steps 40 --seed 0 --resume /ws/ckpt/sft4_allA_ck40_bak > /ws/runs/train4_allA_r.log 2>&1 &
CUDA_VISIBLE_DEVICES=1 python3 train_sft_lora2.py --data /ws/data/sft4_f1.jsonl --out /ws/ckpt/sft4_f1 --enable_thinking --max_len 56000 --epochs 1 --grad_accum 4 --lr 2e-4 --lora_r 32 --lora_alpha 64 --warmup 3 --save_steps 30 --seed 1 --resume /ws/ckpt/sft4_f1_ck30_bak > /ws/runs/train4_f1_r.log 2>&1 &
wait
tail -n 3 /ws/runs/train4_allA_r.log /ws/runs/train4_f1_r.log
