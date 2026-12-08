#!/bin/bash
sleep 15
cd /ws/exp/inj
if [ ! -d /ws/exp/inj/evalmon/adapter_b ]; then
  if [ -d /ws/exp/inj/adapter_augA ]; then cp -r /ws/exp/inj/adapter_augA /ws/exp/inj/evalmon/adapter_b; else python3 -m amr_model.convert_lora /ws/ckpt/sft6_augA /ws/exp/inj/evalmon/adapter_b; fi
fi
python3 eval_aug.py --monitor_dir /ws/exp/inj/evalmon --out /ws/exp/inj/eval_aug.json > eval_aug.log 2>&1
tail -n 3 eval_aug.log
