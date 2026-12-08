#!/bin/bash
cd /ws/methods/tv7/train
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
python3 train_tv.py --data /ws/data/tv7b_sft.jsonl --out /ws/ckpt/tv8b_full --epochs 2 --max_tokens 9000 --w_verdict 5 > /ws/runs/tv8b_full_train.log 2>&1
tail -n 2 /ws/runs/tv8b_full_train.log
