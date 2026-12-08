"""Rename PEFT keys trained on AutoModelForCausalLM (base_model.model.model.layers...) to the Qwen3.5 ConditionalGeneration naming that vLLM's LoRA loader expects
(base_model.model.model.language_model.layers...). usage: rename_lora.py SRC_ADAPTER DST_ADAPTER"""
import json, os, shutil, sys
from safetensors import safe_open
from safetensors.torch import save_file
src, dst = sys.argv[1], sys.argv[2]
os.makedirs(dst, exist_ok=True)
t = {}
with safe_open(os.path.join(src, 'adapter_model.safetensors'), 'pt') as f:
    for k in f.keys():
        assert k.startswith('base_model.model.model.layers.'), k
        t[k.replace('base_model.model.model.layers.', 'base_model.model.model.language_model.layers.', 1)] = f.get_tensor(k)
save_file(t, os.path.join(dst, 'adapter_model.safetensors'), metadata={'format': 'pt'})
shutil.copy(os.path.join(src, 'adapter_config.json'), os.path.join(dst, 'adapter_config.json'))
print('renamed', len(t))
