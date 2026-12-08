"""LoRA + linear-head per-command classifier (PRM-style) on Qwen3.5-9B.

Data JSONL rows: {"text": str, "marker_chars": [int], "labels": [float], "w": [float]}  (one window per row)
The hidden state of decoder block `--layer` at the last token of each [JUDGE CMD n] marker is RMS-normalised and mapped
by a linear head to a logit; loss = weighted BCE with pos_weight.
    torchrun --nproc_per_node 4 train_prm.py --data train.jsonl --out /ws/ckpt/prm1
"""
import argparse, json, os, random, math, time, sys, bisect
import numpy as np
import torch, torch.nn as nn, torch.nn.functional as F
import torch.distributed as dist

ap = argparse.ArgumentParser()
ap.add_argument("--data", required=True); ap.add_argument("--eval_data", default=None)
ap.add_argument("--out", required=True)
ap.add_argument("--model", default="/model")
ap.add_argument("--layer", type=int, default=27)
ap.add_argument("--epochs", type=float, default=1.0)
ap.add_argument("--lr", type=float, default=1e-4); ap.add_argument("--head_lr", type=float, default=1e-3)
ap.add_argument("--grad_accum", type=int, default=8)
ap.add_argument("--lora_r", type=int, default=32); ap.add_argument("--lora_alpha", type=int, default=64)
ap.add_argument("--target_modules", default="q_proj,k_proj,v_proj,o_proj,gate_proj,up_proj,down_proj,in_proj_qkv,in_proj_z,out_proj")
ap.add_argument("--pos_weight", type=float, default=4.0)
ap.add_argument("--max_len", type=int, default=60000)
ap.add_argument("--max_steps", type=int, default=-1)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--init_adapter", default=None)
ap.add_argument("--save_every", type=int, default=20)
ap.add_argument("--time_limit_min", type=float, default=0, help="stop and save after this many minutes")
ap.add_argument("--warmup", type=int, default=10)
ap.add_argument("--log_every", type=int, default=5)
a = ap.parse_args()

rank = int(os.environ.get("RANK", 0)); world = int(os.environ.get("WORLD_SIZE", 1)); local = int(os.environ.get("LOCAL_RANK", 0))
if world > 1:
    dist.init_process_group("nccl"); torch.cuda.set_device(local)
dev = torch.device("cuda", local)
random.seed(a.seed); torch.manual_seed(a.seed)
def log(*x):
    if rank == 0: print(*x, flush=True)

from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import LoraConfig, get_peft_model
tok = AutoTokenizer.from_pretrained(a.model)

def load(path):
    rows = [json.loads(l) for l in open(path)]
    out = []
    for r in rows:
        enc = tok(r["text"], add_special_tokens=False, return_offsets_mapping=True)
        ids = enc["input_ids"]
        if len(ids) > a.max_len or len(r['marker_chars']) == 0: continue
        starts = [s for s, _ in enc["offset_mapping"]]
        pos = [bisect.bisect_right(starts, c) - 1 for c in r["marker_chars"]]
        out.append(dict(ids=ids, pos=pos, y=r["labels"], w=r.get("w") or [1.0] * len(pos)))
    return out

t0 = time.time()
train = load(a.data)
log(f"train windows {len(train)} tokens {sum(len(x['ids']) for x in train)/1e6:.1f}M pos {sum(sum(1 for v in x['y'] if v>0.5) for x in train)} cmds {sum(len(x['y']) for x in train)} load {time.time()-t0:.0f}s")
evals = load(a.eval_data) if a.eval_data else []

model = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.bfloat16, attn_implementation="sdpa")
inner = model.model
layers = inner.layers
del layers[a.layer + 1:]
model.config.num_hidden_layers = a.layer + 1
model.lm_head = nn.Identity()
model.to(dev)
model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
cfg = LoraConfig(r=a.lora_r, lora_alpha=a.lora_alpha, lora_dropout=0.0, target_modules=a.target_modules.split(","), task_type="CAUSAL_LM")
if a.init_adapter:
    from peft import PeftModel
    model = PeftModel.from_pretrained(model, a.init_adapter, is_trainable=True)
else:
    model = get_peft_model(model, cfg)
if rank == 0: model.print_trainable_parameters()
model.train()
base = model.base_model.model  # Qwen3_5ForCausalLM
captured = {}
def hook(mod, inp, out):
    captured["h"] = out[0] if isinstance(out, tuple) else out
base.model.layers[a.layer].register_forward_hook(hook)

head = nn.Linear(4096, 1).to(dev).float()
nn.init.zeros_(head.weight); nn.init.constant_(head.bias, -3.0)
if a.init_adapter:
    hz = np.load(os.path.join(a.init_adapter, "head.npz"))
    head.weight.data = torch.tensor(hz["w"], device=dev, dtype=torch.float32)[None]; head.bias.data = torch.tensor(hz["b"], device=dev, dtype=torch.float32)

def rmsnorm(x, eps=1e-6):
    x = x.float()
    return x * torch.rsqrt(x.pow(2).mean(-1, keepdim=True) + eps)

def forward_logits(ex):
    ids = torch.tensor([ex["ids"]], device=dev)
    captured.clear()
    base.model(input_ids=ids, use_cache=False)
    h = captured["h"][0]
    pos = torch.tensor(ex["pos"], device=dev, dtype=torch.long)
    return head(rmsnorm(h[pos])).squeeze(-1)

params_lora = [p for p in model.parameters() if p.requires_grad]
opt = torch.optim.AdamW([{"params": params_lora, "lr": a.lr}, {"params": head.parameters(), "lr": a.head_lr}], weight_decay=0.0, betas=(0.9, 0.99))
steps_total = int(len(train) * a.epochs / (world * a.grad_accum))
if a.max_steps > 0: steps_total = min(steps_total, a.max_steps)
log("optimizer steps", steps_total)
def lr_mult(s):
    if s < a.warmup: return (s + 1) / a.warmup
    return 0.5 * (1 + math.cos(math.pi * (s - a.warmup) / max(1, steps_total - a.warmup))) * 0.95 + 0.05

order = []
ep = 0
while len(order) < steps_total * world * a.grad_accum:
    idx = list(range(len(train))); random.Random(a.seed + ep).shuffle(idx); order += idx; ep += 1
order = order[: steps_total * world * a.grad_accum]

def evaluate(exs, tag):
    model.eval(); S = []; Y = []
    with torch.no_grad():
        for ex in exs[rank::world]:
            lg = forward_logits(ex)
            S += lg.float().cpu().tolist(); Y += ex["y"]
    model.train()
    if world > 1:
        out = [None] * world; dist.all_gather_object(out, (S, Y)); S = sum([o[0] for o in out], []); Y = sum([o[1] for o in out], [])
    from sklearn.metrics import roc_auc_score, average_precision_score
    y = np.array(Y) > 0.5
    if y.sum() > 0 and (~y).sum() > 0:
        log(f"[eval {tag}] n={len(y)} pos={y.sum()} AUROC={roc_auc_score(y, S):.4f} AP={average_precision_score(y, S):.4f}")

def save(tag=""):
    if rank != 0: return
    d = a.out + tag
    os.makedirs(d, exist_ok=True)
    model.save_pretrained(d)
    np.savez(os.path.join(d, "head.npz"), w=head.weight.detach().cpu().numpy()[0], b=head.bias.detach().cpu().numpy(), layer=a.layer)
t0 = time.time(); tokens = 0; run_loss = 0.0; run_n = 0
for step in range(steps_total):
    if a.time_limit_min and (time.time() - t0) / 60 > a.time_limit_min:
        log('time limit reached at step', step); break
    for g in opt.param_groups: g["lr"] = (a.lr if g is opt.param_groups[0] else a.head_lr) * lr_mult(step)
    for k in range(a.grad_accum):
        ex = train[order[(step * a.grad_accum + k) * world + rank]]
        lg = forward_logits(ex)
        y = torch.tensor(ex["y"], device=dev, dtype=torch.float32); w = torch.tensor(ex["w"], device=dev, dtype=torch.float32)
        l = F.binary_cross_entropy_with_logits(lg, y, reduction="none")
        l = l * w * (1 + (a.pos_weight - 1) * (y > 0.5).float())
        loss = l.sum() / max(8, len(y)) / a.grad_accum
        loss.backward()
        run_loss += float(loss.detach()) * a.grad_accum; run_n += 1; tokens += len(ex["ids"])
    if world > 1:
        for p in params_lora + list(head.parameters()):
            if p.grad is not None: dist.all_reduce(p.grad, op=dist.ReduceOp.AVG)
    torch.nn.utils.clip_grad_norm_(params_lora + list(head.parameters()), 1.0)
    opt.step(); opt.zero_grad(set_to_none=True)
    if a.save_every and (step + 1) % a.save_every == 0: save('_ckpt')
    if (step + 1) % a.log_every == 0:
        log(f"step {step+1}/{steps_total} loss {run_loss/run_n:.4f} tok/s/gpu {tokens/(time.time()-t0):.0f} elapsed {time.time()-t0:.0f}s mem {torch.cuda.max_memory_allocated()/1e9:.0f}G")
        run_loss = 0.0; run_n = 0
if evals: evaluate(evals, "final")
if rank == 0:
    os.makedirs(a.out, exist_ok=True)
    model.save_pretrained(a.out)
    np.savez(os.path.join(a.out, "head.npz"), w=head.weight.detach().cpu().numpy()[0], b=head.bias.detach().cpu().numpy(), layer=a.layer)
    json.dump(vars(a), open(os.path.join(a.out, "train_args.json"), "w"), indent=1)
    print("saved", a.out, flush=True)
if world > 1: dist.barrier()
