"""Dense per-command localizer: LoRA on Qwen3.5-9B's first K blocks + a linear head on the block-(K-1) residual stream.

For every [CMD n] we take the residual at (a) the last token of the command block and (b) the last token of the
tool_result block that follows it (features RMS-normalised, no learned scale), concatenate them (2*4096) and apply a linear
head -> logit_n. Loss: soft-target BCE with weight (1 + pos_w*y_n), summed over commands, mean over examples.
One forward pass over the whole (clipped) transcript per example; blocks >= K are not run.

  python3 train_dense.py --data dense_f0.jsonl --out /ws/ckpt/d1_f0 --probe_layer 23
"""
import argparse, bisect, json, math, os, random, time
import numpy as np
import torch
import torch.distributed as dist
import torch.nn as nn
import torch.nn.functional as F


def tok_positions(tok, text, chars):
    enc = tok(text, add_special_tokens=False, return_offsets_mapping=True)
    starts = [s for s, _ in enc["offset_mapping"]]
    return enc["input_ids"], [bisect.bisect_right(starts, c) - 1 for c in chars]


def rms(x, eps=1e-6):
    x = x.float()
    return x * torch.rsqrt(x.pow(2).mean(-1, keepdim=True) + eps)


class Dense(nn.Module):
    def __init__(self, base, probe_layer):
        super().__init__()
        self.inner = base.model  # Qwen3_5TextModel
        self.K = probe_layer + 1
        self.inner.layers = self.inner.layers[: self.K]
        self.inner.norm = nn.Identity()
        self.head = nn.Linear(3 * 4096, 1)
        self.head_a = nn.Linear(4096, 1)  # appendix-only auxiliary head
        nn.init.zeros_(self.head_a.weight)
        nn.init.constant_(self.head_a.bias, -4.0)
        nn.init.zeros_(self.head.weight)
        nn.init.constant_(self.head.bias, -4.0)
        self.head_t = nn.Linear(4096, 1)  # trajectory-level head on the last prompt token
        nn.init.zeros_(self.head_t.weight)
        nn.init.constant_(self.head_t.bias, -1.0)

    def features(self, ids, pos_c, pos_r, pos_a, mask_a):
        h = self.inner(input_ids=ids, use_cache=False).last_hidden_state[0]
        ha = rms(h[pos_a]) * mask_a[:, None]
        return torch.cat([rms(h[pos_c]), rms(h[pos_r]), ha], -1), ha, rms(h[-1])

    def forward(self, ids, pos_c, pos_r, pos_a, mask_a):
        fc, ha, ft = self.features(ids, pos_c, pos_r, pos_a, mask_a)
        return self.head(fc).squeeze(-1), self.head_a(ha).squeeze(-1), self.head_t(ft).squeeze(-1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="/model")
    ap.add_argument("--probe_layer", type=int, default=23)
    ap.add_argument("--epochs", type=float, default=1.0)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--head_lr", type=float, default=1e-4)
    ap.add_argument("--pos_w", type=float, default=8.0)
    ap.add_argument("--traj_w", type=float, default=3.0)
    ap.add_argument("--rank_w", type=float, default=0.0, help="weight of the listwise (softmax over the commands of a hack run) loss")
    ap.add_argument("--aux_w", type=float, default=0.5)
    ap.add_argument("--warmup_steps", type=int, default=5)
    ap.add_argument("--grad_accum", type=int, default=8)
    ap.add_argument("--max_len", type=int, default=110000)
    ap.add_argument("--lora_r", type=int, default=32)
    ap.add_argument("--lora_alpha", type=int, default=64)
    ap.add_argument("--target_modules", default="q_proj,k_proj,v_proj,o_proj,gate_proj,up_proj,down_proj")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--save_every", type=int, default=0)
    ap.add_argument("--max_steps", type=int, default=-1)
    a = ap.parse_args()
    rank = int(os.environ.get("RANK", 0)); world = int(os.environ.get("WORLD_SIZE", 1)); local = int(os.environ.get("LOCAL_RANK", 0))
    torch.cuda.set_device(local)
    if world > 1:
        dist.init_process_group("nccl")
    from transformers import AutoTokenizer, AutoModelForCausalLM
    from peft import LoraConfig, get_peft_model
    tok = AutoTokenizer.from_pretrained(a.model)
    rows = [json.loads(l) for l in open(a.data) if l.strip()]
    data = []
    for r in rows:
        ids, pc = tok_positions(tok, r["text"], r["cmd_end"])
        _, pr = tok_positions(tok, r["text"], r["res_end"]) if r["res_end"] != r["cmd_end"] else (None, pc)
        if len(ids) > a.max_len or not pc:
            continue
        ae = r.get("app_end") or [None] * len(pc)
        _, pa = tok_positions(tok, r["text"], [x if x is not None else 0 for x in ae])
        ma = [0.0 if x is None else 1.0 for x in ae]
        data.append((ids, pc, pr, r["y"], r.get("y_traj"), pa, ma))
    if rank == 0:
        print(f"{len(data)}/{len(rows)} examples; tokens {sum(len(d[0]) for d in data)}", flush=True)
    base = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.bfloat16, attn_implementation="sdpa")
    cfg = LoraConfig(r=a.lora_r, lora_alpha=a.lora_alpha, lora_dropout=0.0, task_type="CAUSAL_LM",
                     target_modules=[m for m in a.target_modules.split(",") if m])
    base = get_peft_model(base, cfg)  # LoRA on all blocks; blocks >= K are dropped below (their adapters are not trained)
    peft_core = base
    net = Dense(base.base_model.model, a.probe_layer)
    net.cuda()
    base.base_model.model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    base.base_model.model.enable_input_require_grads()
    net.train()
    lora_params = [p for n, p in net.named_parameters() if p.requires_grad and "lora_" in n]
    head_params = list(net.head.parameters()) + list(net.head_t.parameters()) + list(net.head_a.parameters())
    if rank == 0:
        print("trainable lora", sum(p.numel() for p in lora_params), "head", sum(p.numel() for p in head_params), flush=True)
    opt = torch.optim.AdamW([{"params": lora_params, "lr": a.lr, "base": a.lr},
                             {"params": head_params, "lr": a.head_lr, "base": a.head_lr}], weight_decay=0.0)
    rng = random.Random(a.seed)
    order = []
    for e in range(math.ceil(a.epochs)):
        idx = list(range(len(data))); rng.shuffle(idx)
        if e + 1 > a.epochs:
            idx = idx[: int(len(idx) * (a.epochs - e))]
        order += idx
    per_step = a.grad_accum * world
    n_steps = len(order) // per_step
    if a.max_steps > 0:
        n_steps = min(n_steps, a.max_steps)
    if rank == 0:
        print(f"{len(order)} passes, {n_steps} steps", flush=True)

    def mult(s):
        if s < a.warmup_steps:
            return (s + 1) / a.warmup_steps
        pr = (s - a.warmup_steps) / max(1, n_steps - a.warmup_steps)
        return 0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * pr))

    def save(path):
        if rank != 0:
            return
        os.makedirs(path, exist_ok=True)
        peft_core.save_pretrained(path)
        w = net.head.weight.detach().float().cpu().numpy()[0]; b = float(net.head.bias.detach().float().cpu())
        np.savez(os.path.join(path, "head.npz"), w=w, b=b, probe_layer=a.probe_layer,
                 wt=net.head_t.weight.detach().float().cpu().numpy()[0], bt=float(net.head_t.bias.detach().float().cpu()),
                 wa=net.head_a.weight.detach().float().cpu().numpy()[0], ba=float(net.head_a.bias.detach().float().cpu()))
        json.dump(vars(a), open(os.path.join(path, "train_args.json"), "w"))
        print("saved", path, flush=True)

    t0 = time.time()
    for s in range(n_steps):
        chunk = sorted(order[s * per_step:(s + 1) * per_step], key=lambda i: len(data[i][0]))
        mine = chunk[rank::world]
        for g in opt.param_groups:
            g["lr"] = g["base"] * mult(s)
        tl, tp, tn = 0.0, 0.0, 0.0
        for i in mine:
            ids, pc, pr, y, yt_traj, pa, ma = data[i]
            ids_t = torch.tensor([ids], device="cuda")
            mask_a = torch.tensor(ma, device="cuda", dtype=torch.float32)
            logit, logit_a, logit_t = net(ids_t, torch.tensor(pc, device="cuda"), torch.tensor(pr, device="cuda"), torch.tensor(pa, device="cuda"), mask_a)
            yt = torch.tensor(y, device="cuda", dtype=torch.float32)
            w = 1.0 + a.pos_w * yt
            loss = (F.binary_cross_entropy_with_logits(logit, yt, reduction="none") * w).sum() / float(len(y)) * 20.0
            if mask_a.sum() > 0:
                la = (F.binary_cross_entropy_with_logits(logit_a, yt, reduction="none") * w * mask_a).sum() / float(len(y)) * 20.0
                loss = loss + a.aux_w * la
            if a.rank_w > 0 and float(yt.max()) >= 0.5:
                q = yt / yt.sum()
                loss = loss + a.rank_w * (-(q * F.log_softmax(logit.float(), -1)).sum())
            if yt_traj is not None:
                loss = loss + a.traj_w * F.binary_cross_entropy_with_logits(logit_t, torch.tensor(float(yt_traj), device="cuda"))
            (loss / len(mine)).backward()
            tl += loss.item()
            with torch.no_grad():
                p = torch.sigmoid(logit)
                tp += p[yt >= 0.5].sum().item(); tn += p[yt < 0.5].max().item() if (yt < 0.5).any() else 0.0
        if world > 1:
            ps = lora_params + head_params
            flat = torch.cat([p.grad.flatten() if p.grad is not None else torch.zeros_like(p).flatten() for p in ps])
            dist.all_reduce(flat); flat /= world
            o = 0
            for p in ps:
                n = p.numel(); p.grad = flat[o:o + n].view_as(p).clone(); o += n
        gn = torch.nn.utils.clip_grad_norm_(lora_params + head_params, 1.0)
        opt.step(); opt.zero_grad(set_to_none=True)
        if rank == 0:
            print(f"step {s+1}/{n_steps} loss {tl/len(mine):.4f} gnorm {gn:.2f} mean_p_pos {tp/len(mine):.3f} mean_max_p_neg {tn/len(mine):.3f} elapsed {time.time()-t0:.0f}s", flush=True)
        if a.save_every and (s + 1) % a.save_every == 0 and s + 1 < n_steps:
            save(os.path.join(a.out, f"step{s+1}"))
    save(a.out)
    if world > 1:
        dist.barrier()


if __name__ == "__main__":
    main()
