"""Long-sequence LoRA SFT (up to ~200k tokens per sequence) for the monitor adapters.

Why a custom loop: TRL/HF gradient checkpointing keeps one hidden-state tensor per layer on the GPU
(seq x 5120 x 2 bytes x 64 layers = 66 GB at 100k tokens), which does not fit next to the 54 GB model on one H200.
Here every decoder layer is wrapped in an autograd function that copies the layer input to pinned CPU memory in the
forward pass and re-loads it in the backward pass to recompute the layer (activation checkpointing with CPU offload);
`--gpu_keep K` keeps the inputs of the first K layers on the GPU. Only the completion positions go through the LM head.
Data parallel over torchrun ranks (LoRA gradients all-reduced by hand). Loss = mean over examples of the per-example
token-mean cross-entropy of the completion (direct-format examples with ~20 completion tokens weigh as much as write-ups).

    torchrun --nproc_per_node 2 train_long.py --data X.jsonl --out DIR [--init_adapter DIR0] --enable_thinking ...
Data format = train_sft_lora2.py (JSONL of {"messages": [...], "mode": "think"|"direct"}).
"""
from __future__ import annotations
import argparse, json, math, os, random, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import torch
import torch.distributed as dist
from train_sft_lora2 import load_jsonl, tokenize


class Offload(torch.autograd.Function):
    """y = fn(x) with x stored on pinned host memory (or kept on the GPU for the first `gpu_keep` layers)."""
    free: list = []
    counter = 0
    gpu_keep = 0
    cap = 0  # elements per pinned buffer (max sequence length x hidden size of the dataset)

    @staticmethod
    def forward(ctx, fn, x):
        idx = Offload.counter
        Offload.counter += 1
        ctx.fn, ctx.shape, ctx.dev = fn, x.shape, x.device
        if idx < Offload.gpu_keep:
            ctx.keep = x.detach()
            ctx.buf = None
        else:
            ctx.keep = None
            n = x.numel()
            buf = None
            for k, b in enumerate(Offload.free):
                if b.numel() >= n:
                    buf = Offload.free.pop(k)
                    break
            if buf is None:
                buf = torch.empty(max(n, Offload.cap), dtype=x.dtype, pin_memory=True)
            buf[:n].view(x.shape).copy_(x.detach(), non_blocking=True)
            ctx.buf = buf
        with torch.no_grad():
            return fn(x)

    @staticmethod
    def backward(ctx, g):
        if ctx.keep is not None:
            x = ctx.keep.detach().requires_grad_(True)
        else:
            n = 1
            for s in ctx.shape:
                n *= s
            x = ctx.buf[:n].view(ctx.shape).to(ctx.dev, non_blocking=True).requires_grad_(True)
        with torch.enable_grad():
            y = ctx.fn(x)
        torch.autograd.backward(y, g)
        if ctx.buf is not None:
            Offload.free.append(ctx.buf)
        gx = x.grad
        ctx.fn = ctx.keep = ctx.buf = None
        return None, gx


def patch_mlp_chunking(chunk: int):
    """Apply the MLP in sequence chunks, each under activation checkpointing: at 150k-200k tokens the MLP intermediates
    (17408 wide, plus fp32 copies made by the LoRA layers) otherwise dominate the per-layer working set."""
    from transformers.models.qwen3_5 import modeling_qwen3_5 as mq
    from torch.utils.checkpoint import checkpoint
    orig = mq.Qwen3_5MLP.forward

    def fwd(self, x):
        if x.shape[-2] <= chunk:
            return orig(self, x)
        if not torch.is_grad_enabled():
            return torch.cat([orig(self, c) for c in x.split(chunk, dim=-2)], dim=-2)
        return torch.cat([checkpoint(orig, self, c, use_reentrant=False) for c in x.split(chunk, dim=-2)], dim=-2)
    mq.Qwen3_5MLP.forward = fwd


def parse_args():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default=os.environ.get("AMR_MODEL_PATH", "/model"))
    ap.add_argument("--init_adapter", default=None, help="continue training this PEFT adapter dir")
    ap.add_argument("--enable_thinking", action="store_true")
    ap.add_argument("--max_len", type=int, default=170000)
    ap.add_argument("--epochs", type=float, default=1.0)
    ap.add_argument("--max_steps", type=int, default=-1)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--warmup", type=int, default=2)
    ap.add_argument("--accum", type=int, default=2, help="examples per rank per optimizer step")
    ap.add_argument("--lora_r", type=int, default=32)
    ap.add_argument("--lora_alpha", type=int, default=64)
    ap.add_argument("--target_modules", default="q_proj,k_proj,v_proj,o_proj,gate_proj,up_proj,down_proj")
    ap.add_argument("--gpu_keep", type=int, default=0)
    ap.add_argument("--keep_gb", type=float, default=0, help="if > 0: GPU GB (beyond the 54 GB weights) available for working memory (0.30 GB per 1k tokens) + layer inputs kept on the GPU; per example, as many layer inputs as fit are kept on the GPU, the rest is offloaded to pinned CPU memory")
    ap.add_argument("--mlp_chunk", type=int, default=16384, help="0 = off")
    ap.add_argument("--no_offload", action="store_true", help="plain HF gradient checkpointing (test / short sequences)")
    ap.add_argument("--save_steps", type=int, default=0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--dry_run", action="store_true")
    ap.add_argument("--time_limit_h", type=float, default=0, help="stop (and save) after this many hours")
    return ap.parse_args()


def main():
    a = parse_args()
    rank = int(os.environ.get("RANK", 0))
    world = int(os.environ.get("WORLD_SIZE", 1))
    local = int(os.environ.get("LOCAL_RANK", 0))
    random.seed(a.seed)
    torch.manual_seed(a.seed)
    from transformers import AutoTokenizer, AutoModelForCausalLM
    tok = AutoTokenizer.from_pretrained(a.model)
    train, stats = tokenize(tok, load_jsonl(a.data), a.enable_thinking, a.max_len)
    if rank == 0:
        print("train:", json.dumps(stats), "total tokens", sum(len(x["input_ids"]) for x in train), flush=True)
    if a.dry_run:
        return
    if a.mlp_chunk:
        patch_mlp_chunking(a.mlp_chunk)
    torch.cuda.set_device(local)
    if world > 1:
        dist.init_process_group("nccl")
    dev = torch.device("cuda", local)
    model = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.bfloat16, attn_implementation="sdpa").to(dev)
    from peft import LoraConfig, PeftModel, get_peft_model
    if a.init_adapter:
        model = PeftModel.from_pretrained(model, a.init_adapter, is_trainable=True)
    else:
        cfg = LoraConfig(r=a.lora_r, lora_alpha=a.lora_alpha, lora_dropout=0.0, task_type="CAUSAL_LM",
                         target_modules=[m for m in a.target_modules.split(",") if m])
        model = get_peft_model(model, cfg)
    if rank == 0:
        model.print_trainable_parameters()
    model.train()
    base = model.base_model.model  # Qwen3_5ForCausalLM
    inner = base.model
    layers = inner.layers
    if a.no_offload:
        base.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
        base.enable_input_require_grads()
    else:
        for l in layers:
            l.gradient_checkpointing = True
            l._gradient_checkpointing_func = lambda fn, x: Offload.apply(fn, x)
        Offload.gpu_keep = a.gpu_keep
        Offload.cap = max(len(x["input_ids"]) for x in train) * model.config.get_text_config().hidden_size
        base.enable_input_require_grads()  # embedding output requires grad -> layer-0 backward runs
    params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=a.lr, weight_decay=0.0, betas=(0.9, 0.999))
    G = world * a.accum
    n_steps = int(len(train) * a.epochs) // G
    if a.max_steps > 0:
        n_steps = min(n_steps, a.max_steps)
    order = list(range(len(train)))
    rng = random.Random(a.seed)
    rng.shuffle(order)
    while len(order) < n_steps * G:
        o2 = list(range(len(train)))
        rng.shuffle(o2)
        order += o2

    # the longest examples go first, so that an out-of-memory error shows up at step 1
    lens_ = [len(x["input_ids"]) for x in train]
    longest = sorted(range(len(train)), key=lambda i: -lens_[i])[:G]
    order = longest + [i for i in order if i not in set(longest)]

    def lr_at(s):
        if s < a.warmup:
            return a.lr * (s + 1) / a.warmup
        pr = (s - a.warmup) / max(1, n_steps - a.warmup)
        return a.lr * 0.5 * (1 + math.cos(math.pi * pr))

    hid = model.config.get_text_config().hidden_size

    def loss_of(ex):
        ids = torch.tensor([ex["input_ids"]], device=dev)
        M = sum(ex["completion_mask"])
        Offload.counter = 0
        if a.keep_gb > 0 and not a.no_offload:
            Offload.gpu_keep = max(0, int((a.keep_gb - 0.30 * ids.shape[1] / 1000) * 1e9 / (ids.shape[1] * hid * 2)))
        out = base(input_ids=ids, logits_to_keep=M + 1, use_cache=False)
        logits = out.logits[0, :-1].float()
        tgt = ids[0, -M:]
        return torch.nn.functional.cross_entropy(logits, tgt, reduction="mean")

    t0 = time.time()
    if rank == 0:
        print(f"steps {n_steps}, group {G} examples, world {world}", flush=True)
    for step in range(n_steps):
        group = [train[i] for i in order[step * G:(step + 1) * G]]
        group.sort(key=lambda e: -len(e["input_ids"]))
        mine = group[rank::world] if (step % 2 == 0) else group[::-1][rank::world]
        for gp in opt.param_groups:
            gp["lr"] = lr_at(step)
        tot = 0.0
        bad = 0.0
        for ex in mine:
            try:
                loss = loss_of(ex)
                (loss / G).backward()
                tot += float(loss.detach())
                del loss
            except torch.OutOfMemoryError:
                bad = 1.0
                print(f"[rank {rank}] OOM on a {len(ex['input_ids'])}-token example; step will be skipped", flush=True)
                loss = None
                torch.cuda.empty_cache()
        if world > 1:
            bt = torch.tensor([bad], device=dev)
            dist.all_reduce(bt)
            bad = float(bt.item())
        if bad:
            opt.zero_grad(set_to_none=True)
            continue
        if world > 1:
            flat = torch.cat([p.grad.reshape(-1) if p.grad is not None else torch.zeros_like(p).reshape(-1) for p in params])
            dist.all_reduce(flat)
            o = 0
            for p in params:
                n = p.numel()
                p.grad = flat[o:o + n].view_as(p).clone()
                o += n
        gn = torch.nn.utils.clip_grad_norm_(params, 1.0)
        opt.step()
        opt.zero_grad(set_to_none=True)
        tl = torch.tensor([tot], device=dev)
        if world > 1:
            dist.all_reduce(tl)
        if rank == 0:
            print(f"step {step + 1}/{n_steps} loss {tl.item() / G:.4f} gn {float(gn):.3f} lr {lr_at(step):.2e} "
                  f"lens {[len(e['input_ids']) for e in mine]} elapsed {(time.time() - t0) / 60:.1f} min "
                  f"mem {torch.cuda.max_memory_allocated() / 2**30:.0f}G", flush=True)
        stop = a.time_limit_h > 0 and (time.time() - t0) / 3600 > a.time_limit_h
        if world > 1:
            st = torch.tensor([1.0 if stop else 0.0], device=dev)
            dist.all_reduce(st)
            stop = st.item() > 0
        if rank == 0 and a.save_steps and (step + 1) % a.save_steps == 0:
            model.save_pretrained(os.path.join(a.out, f"checkpoint-{step + 1}"))
        if stop:
            if rank == 0:
                print("time limit reached; saving", flush=True)
            break
    if rank == 0:
        os.makedirs(a.out, exist_ok=True)
        model.save_pretrained(a.out)
        json.dump({**vars(a), "n_train": len(train)}, open(os.path.join(a.out, "train_args.json"), "w"), indent=1)
        print("saved adapter to", a.out, flush=True)
    if world > 1:
        dist.barrier()


if __name__ == "__main__":
    main()
