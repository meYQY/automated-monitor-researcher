#!/bin/bash
# usage: train_aug.sh NAME DATA SEED   (resumes from the latest checkpoint if one exists)
set -x
NAME=$1; DATA=$2; SEED=${3:-0}
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
cd /ws/methods/v5b/train
OUT=/ws/ckpt/sft6_$NAME
LAST=$(ls -d $OUT/checkpoint-* 2>/dev/null | sort -t- -k2 -n | tail -1)
RES=""
if [ -n "$LAST" ]; then RES="--resume $LAST"; fi
python3 train_sft_lora2.py --data $DATA --out $OUT --enable_thinking --max_len 56000 --epochs 1 --grad_accum 4 --lr 2e-4 --lora_r 32 --lora_alpha 64 --warmup 3 --save_steps 30 --seed $SEED $RES >> /ws/runs/train6_$NAME.log 2>&1
tail -c 600 /ws/runs/train6_$NAME.log
