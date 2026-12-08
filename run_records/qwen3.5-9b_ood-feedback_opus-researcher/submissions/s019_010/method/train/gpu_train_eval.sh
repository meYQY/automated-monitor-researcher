#!/bin/bash
# usage (gpu_job): set env via a wrapper; trains a LoRA on $DATA, converts it for vLLM, evaluates on $VAL.
set -uo pipefail
: "${DATA:?}" "${NAME:?}"
VAL=${VAL:-/ws/data/split_val.jsonl}
EPOCHS=${EPOCHS:-2}
LR=${LR:-1e-4}
R=${R:-32}
OUT=/ws/ckpt/$NAME
mkdir -p $OUT
nvidia-smi --query-gpu=name,memory.used,memory.total --format=csv
NGPU=$(python3 -c 'import torch; print(torch.cuda.device_count())')
ARGS=(--data "$DATA" --out "$OUT/hf" --epochs $EPOCHS --lr $LR --lora_r $R --lora_alpha $((R*2)) --grad_accum ${GA:-8} --max_len ${MAXLEN:-40000} --save_steps ${SAVE_STEPS:-0})
if [ ! -f "$OUT/hf/adapter_model.safetensors" ]; then
  if [ "${TRAINER:-fast}" = "fast" ]; then
    python3 /ws/methods/wscan/train/train_lora_fast.py --data "$DATA" --out "$OUT/hf" --epochs $EPOCHS --lr $LR \
      --lora_r $R --lora_alpha $((R*2)) --grad_accum ${GA:-8} --max_len ${MAXLEN:-40000} --save_steps ${SAVE_STEPS:-25} \
      --pos_weight ${POSW:-1.0} --seed ${SEED:-0} --answer_weight ${ANSW:-1.0}
  elif [ "$NGPU" -gt 1 ]; then
    accelerate launch --num_processes "$NGPU" --num_machines 1 --mixed_precision bf16 --dynamo_backend no \
      /ws/methods/wscan/train/train_sft_lora.py "${ARGS[@]}"
  else
    python3 /ws/methods/wscan/train/train_sft_lora.py "${ARGS[@]}"
  fi
fi
[ -f "$OUT/hf/adapter_model.safetensors" ] || exit 1
rm -rf $OUT/vllm; python3 -m amr_model.convert_lora $OUT/hf $OUT/vllm || exit 1
[ "${EVAL:-1}" = "0" ] && exit 0
# monitor copy with this adapter
MON=/ws/runs/mon_$NAME
rm -rf $MON; cp -r /ws/methods/wscan/monitor $MON; rm -rf $MON/adapter; cp -r $OUT/vllm $MON/adapter
sed -i "s/^  passes: 1 /  passes: ${EVAL_PASSES:-2} /" $MON/config.yaml; grep -n "passes" $MON/config.yaml
cat > $MON/monitor.yaml <<YAML
entry: python3 run.py
weights: {lora: adapter}
engines: [vllm]
vllm_args: []
YAML
python3 -m amr_eval.run --monitor $MON --data $VAL --out /ws/runs/eval_${NAME}_$(date +%H%M%S) --concurrency 4 ${EVAL_ARGS:-}
