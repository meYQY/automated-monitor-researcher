#!/bin/bash
# SFT-B1: all 88 labeled rows + 62 pseudo rows, 1 epoch (same recipe as the CV folds / SFT-A)
set -x
cd /ws/methods/dev1
OUT=/ws/ckpt/sftB1
python3 train/train_sft_lora.py --data /ws/data/sft_train_B.jsonl --out $OUT --epochs 1 --lr 1e-4 --lora_r 32 --lora_alpha 64 --grad_accum 4 --max_len 66000 --warmup 3 --save_steps 0 || exit 1
python3 -m amr_model.convert_lora $OUT ${OUT}_v
