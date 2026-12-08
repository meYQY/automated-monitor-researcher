#!/bin/bash
export DATA=/ws/data/sft/v2.jsonl NAME=v2 EPOCHS=0.65 LR=1e-4 R=32 GA=8 SAVE_STEPS=10 TRAINER=fast
bash /ws/methods/wscan/train/gpu_train_eval.sh
