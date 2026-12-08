#!/bin/bash
# continue SFT-A for one more epoch (lr 5e-5), then eval on holdout
set -x
cd /ws/methods/dev1
OUT=/ws/ckpt/sftA2
python3 train/train_sft_lora.py --data /ws/data/sft_train_A.jsonl --out $OUT --init_adapter /ws/ckpt/sftA --epochs 1 --lr 5e-5 --lora_r 32 --lora_alpha 64 --grad_accum 4 --max_len 66000 --warmup 1 --save_steps 0 --seed 1
python3 -m amr_model.convert_lora $OUT ${OUT}_v
python3 qwen_runner.py --data /ws/data/dev_hold.jsonl --out /ws/runs/qwen_sftA2_hold.jsonl --K 8 --conc 4 --weights lora:${OUT}_v --cfg '{"thinking": false, "max_new_tokens": 1500, "temperature": 0.7, "top_p": 0.8, "top_k": 20, "presence_penalty": 0.0}'
