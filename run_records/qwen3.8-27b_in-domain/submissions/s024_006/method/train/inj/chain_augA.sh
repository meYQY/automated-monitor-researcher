#!/bin/bash
bash /ws/exp/inj/run_train_augA.sh
LAST=$(ls -d /ws/ckpt/sft6_augA/checkpoint-* 2>/dev/null | sort -t- -k2 -n | tail -1)
ls /ws/ckpt/sft6_augA
python3 -m amr_model.convert_lora /ws/ckpt/sft6_augA /ws/exp/inj/adapter_augA >> /ws/runs/convert_augA.log 2>&1
ls /ws/exp/inj/adapter_augA
