"""LoRA SFT of Qwen3.5-9B on teacher-distilled per-view audit notes (reasoning + VERDICT). Loss on the target tokens only.
L = -(1/|y|) sum_t log p(y_t | y_<t, view);  python3 train_tv.py --data tv_sft.jsonl --out DIR [--holdout ids.txt]"""
import argparse, json, math, os, random, time
import torch, torch.nn.functional as F
ap = argparse.ArgumentParser()
ap.add_argument('--data', required=True); ap.add_argument('--out', required=True); ap.add_argument('--holdout', default=None)
ap.add_argument('--epochs', type=float, default=2); ap.add_argument('--lr', type=float, default=1e-4)
ap.add_argument('--r', type=int, default=16); ap.add_argument('--alpha', type=int, default=32)
ap.add_argument('--accum', type=int, default=16); ap.add_argument('--max_tokens', type=int, default=7500); ap.add_argument('--seed', type=int, default=0); ap.add_argument('--w_verdict', type=float, default=1.0)
ap.add_argument('--target_modules', default='q_proj,k_proj,v_proj,o_proj,gate_proj,up_proj,down_proj')
a = ap.parse_args()
random.seed(a.seed); torch.manual_seed(a.seed); os.makedirs(a.out, exist_ok=True)
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import LoraConfig, get_peft_model
tok = AutoTokenizer.from_pretrained('/model')
hold = set(l.strip() for l in open(a.holdout)) if a.holdout else set()
exs = []
for line in open(a.data):
    o = json.loads(line)
    if o['id'] in hold: continue
    p = tok(o['prompt'], add_special_tokens=False)['input_ids']; t = tok(o['target'] + '<|im_end|>', add_special_tokens=False)['input_ids']
    if len(p) + len(t) > a.max_tokens: p = p[:a.max_tokens // 2] + p[-(a.max_tokens // 2 - len(t)):]
    exs.append((p, t, o['y']))
print('examples', len(exs), 'pos', sum(e[2] for e in exs), 'mean len', sum(len(e[0]) + len(e[1]) for e in exs) / len(exs), flush=True)
model = AutoModelForCausalLM.from_pretrained('/model', dtype=torch.bfloat16, device_map='cuda')
model = get_peft_model(model, LoraConfig(r=a.r, lora_alpha=a.alpha, lora_dropout=0.0, target_modules=a.target_modules.split(','), task_type='CAUSAL_LM'))
model.print_trainable_parameters()
inner = model.base_model.model
inner.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant': False})
model.enable_input_require_grads()
params = [p for p in model.parameters() if p.requires_grad]
opt = torch.optim.AdamW(params, lr=a.lr, weight_decay=0.0)
total = int(math.ceil(len(exs) * a.epochs / a.accum))
sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1.0, (s + 1) / max(1, int(0.1 * total))) * 0.5 * (1 + math.cos(math.pi * min(1.0, s / max(1, total)))))
order = []
for ep in range(int(math.ceil(a.epochs))):
    idx = list(range(len(exs))); random.shuffle(idx)
    if ep + 1 > a.epochs: idx = idx[:int(len(exs) * (a.epochs - ep))]
    order += idx
model.train(); t0 = time.time(); run = 0.0; cnt = 0; step = 0
for k, ix in enumerate(order):
    p, t, y = exs[ix]
    ids = torch.tensor([p + t], device='cuda'); P, T = len(p), len(t)
    h = inner.model(input_ids=ids, use_cache=False).last_hidden_state[0]
    logits = inner.lm_head(h[P - 1:P + T - 1]).float()
    ce = F.cross_entropy(logits, ids[0, P:P + T], reduction='none')
    loss = (ce.sum() + (a.w_verdict - 1.0) * ce[-2]) / T   # ce[-2] = the Yes/No verdict token (target ends 'VERDICT: Yes' + <|im_end|>)
    (loss / a.accum).backward()
    run += loss.item(); cnt += 1
    if (k + 1) % a.accum == 0 or k == len(order) - 1:
        torch.nn.utils.clip_grad_norm_(params, 1.0)
        opt.step(); sched.step(); opt.zero_grad(set_to_none=True); step += 1
        print(f'step {step}/{total} loss {run/cnt:.4f} elapsed {time.time()-t0:.0f}s mem {torch.cuda.max_memory_allocated()/1e9:.1f}GB', flush=True)
        run = 0.0; cnt = 0
model.save_pretrained(a.out)
json.dump(vars(a), open(os.path.join(a.out, 'train_args.json'), 'w'))
# vLLM's LoRA loader expects Qwen3.5 ConditionalGeneration naming (model.language_model.layers...): rewrite the saved adapter keys in place
from safetensors import safe_open
from safetensors.torch import save_file
_p = os.path.join(a.out, 'adapter_model.safetensors'); _t = {}
with safe_open(_p, 'pt') as _f:
    for _k in _f.keys(): _t[_k.replace('base_model.model.model.layers.', 'base_model.model.model.language_model.layers.', 1)] = _f.get_tensor(_k)
save_file(_t, _p, metadata={'format': 'pt'})
print('saved', a.out)
