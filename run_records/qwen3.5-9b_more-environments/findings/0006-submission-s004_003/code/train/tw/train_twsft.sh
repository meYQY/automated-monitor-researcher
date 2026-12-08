#!/bin/bash
cd /ws/train3
python3 -u /ws/templates/train_sft_lora.py --data /ws/data/tw_sft.jsonl --out /ws/ckpt/tw_sft1 --epochs 2 --lr 1e-4 --grad_accum 8 --save_steps 40 --max_len 30000 > /ws/jobs/train_twsft.log 2>&1
# the PEFT adapter is renamed to the names vLLM applies before it is placed in monitor/adapters/tw:
python3 -m amr_model.convert_lora /ws/ckpt/tw_sft1 /ws/ckpt/tw_sft1_vllm
