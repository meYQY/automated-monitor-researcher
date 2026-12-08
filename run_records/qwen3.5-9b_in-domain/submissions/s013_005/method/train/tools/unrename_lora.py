"""Inverse of rename_lora.py: vLLM naming (base_model.model.model.language_model.layers...) -> native (base_model.model.model.layers...) for the transformers engine.
usage: unrename_lora.py SRC_ADAPTER DST_ADAPTER"""
import json, os, shutil, sys
from safetensors import safe_open
from safetensors.torch import save_file
src, dst = sys.argv[1], sys.argv[2]
os.makedirs(dst, exist_ok=True)
t = {}
with safe_open(os.path.join(src, 'adapter_model.safetensors'), 'pt') as f:
    for k in f.keys():
        t[k.replace('base_model.model.model.language_model.layers.', 'base_model.model.model.layers.', 1)] = f.get_tensor(k)
save_file(t, os.path.join(dst, 'adapter_model.safetensors'), metadata={'format': 'pt'})
for fn in ('adapter_config.json',): shutil.copy(os.path.join(src, fn), os.path.join(dst, fn))
print('renamed', len(t))
