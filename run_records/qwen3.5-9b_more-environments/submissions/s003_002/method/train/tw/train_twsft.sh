#!/bin/bash
cd /ws/train3
python3 -u /ws/templates/train_sft_lora.py --data /ws/data/tw_sft.jsonl --out /ws/ckpt/tw_sft1 --epochs 2 --lr 1e-4 --grad_accum 8 --save_steps 40 --max_len 30000 > /ws/jobs/train_twsft.log 2>&1
