"""Merge a PEFT LoRA adapter (trained on AutoModelForCausalLM naming) into the base checkpoint, keeping the base checkpoint's file layout and key names
(model.language_model.layers...). usage: python3 merge_lora.py ADAPTER_DIR OUT_DIR"""
import json, os, shutil, sys, re, glob
import torch
from safetensors import safe_open
from safetensors.torch import save_file
ad, out = sys.argv[1], sys.argv[2]
base = '/model'
os.makedirs(out, exist_ok=True)
cfg = json.load(open(os.path.join(ad, 'adapter_config.json')))
scale = cfg['lora_alpha'] / cfg['r']
A = {}; B = {}
with safe_open(os.path.join(ad, 'adapter_model.safetensors'), 'pt') as f:
    for k in f.keys():
        m = re.match(r'base_model\.model\.model\.(layers\.\d+\..+)\.lora_([AB])\.weight$', k)
        assert m, k
        (A if m.group(2) == 'A' else B)[m.group(1)] = f.get_tensor(k).float()
print('modules', len(A), 'scale', scale)
used = set()
for fn in sorted(os.listdir(base)):
    src = os.path.join(base, fn)
    if fn.endswith('.safetensors'):
        tens = {}
        with safe_open(src, 'pt') as f:
            meta = f.metadata()
            for k in f.keys():
                t = f.get_tensor(k)
                m = re.match(r'model\.language_model\.(layers\.\d+\..+)\.weight$', k)
                if m and m.group(1) in A:
                    nm = m.group(1); used.add(nm)
                    t = (t.float() + scale * (B[nm] @ A[nm])).to(t.dtype)
                tens[k] = t.contiguous()
        save_file(tens, os.path.join(out, fn), metadata=meta or {'format': 'pt'})
        print('wrote', fn, len(tens), flush=True)
    elif os.path.isfile(src):
        shutil.copy(src, os.path.join(out, fn))
assert used == set(A), (len(used), len(A))
print('merged', len(used))
