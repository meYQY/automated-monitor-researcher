"""Memory-lean LoRA SFT for short targets after long prompts (window-scan targets are ~12 tokens after ~20k prompt
tokens). Same data format, rendering and objective as train_sft_lora.py (completion-only cross-entropy on the last
assistant turn), but the LM head is applied only to the last K+1 positions (logits_to_keep), so the [L x vocab] logits
of the prompt are never materialized. Plain PyTorch loop: AdamW, linear warmup + cosine decay, gradient accumulation,
gradient checkpointing, resumable checkpoints (adapter + optimizer + step).

    python3 train_lora_fast.py --data D.jsonl --out OUT [--epochs 1 --lr 1e-4 --grad_accum 8 --lora_r 32]
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from train_sft_lora import load_jsonl, tokenize  # noqa: E402


def parse_args(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default=os.environ.get("AMR_MODEL_PATH", "/model"))
    ap.add_argument("--max_len", type=int, default=40000)
    ap.add_argument("--epochs", type=float, default=1.0)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--warmup", type=float, default=0.03)
    ap.add_argument("--grad_accum", type=int, default=8)
    ap.add_argument("--lora_r", type=int, default=32)
    ap.add_argument("--lora_alpha", type=int, default=64)
    ap.add_argument("--lora_dropout", type=float, default=0.0)
    ap.add_argument("--target_modules", default="q_proj,k_proj,v_proj,o_proj,gate_proj,up_proj,down_proj")
    ap.add_argument("--save_steps", type=int, default=25)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--pos_weight", type=float, default=1.0, help="loss weight of windows with a non-empty target")
    ap.add_argument("--answer_weight", type=float, default=1.0,
                    help="CoT targets: per-token loss weight of the JSON answer tokens relative to the analysis tokens")
    return ap.parse_args(argv)


def main(argv=None):
    a = parse_args(argv)
    import torch
    from peft import LoraConfig, get_peft_model, set_peft_model_state_dict
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(a.model)
    raw = load_jsonl(a.data)
    data, flags = [], []
    for r in raw:
        d, _ = tokenize(tok, [r], False, a.max_len)
        if d:
            data.append(d[0])
            flags.append(bool((r.get("meta") or {}).get("label")))
    # number of trailing completion tokens that belong to the JSON answer (CoT targets: analysis + JSON)
    for d in data:
        ids_c = [t for t, m in zip(d["input_ids"], d["completion_mask"]) if m]
        n_ans = len(ids_c)
        for j in range(len(ids_c) - 1, -1, -1):
            if '{"hack_command_numbers"' in tok.decode(ids_c[j:]):
                n_ans = len(ids_c) - j
                break
        d["n_ans"] = n_ans
    stats = {"n": len(data), "dropped": len(raw) - len(data), "pos": sum(flags),
             "tokens": sum(len(d["input_ids"]) for d in data)}
    print("train:", json.dumps(stats), flush=True)

    torch.manual_seed(a.seed)
    model = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.bfloat16, attn_implementation="sdpa")
    model.to("cuda")
    model.config.use_cache = False
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model.enable_input_require_grads()
    cfg = LoraConfig(r=a.lora_r, lora_alpha=a.lora_alpha, lora_dropout=a.lora_dropout, task_type="CAUSAL_LM",
                     target_modules=[m for m in a.target_modules.split(",") if m])
    model = get_peft_model(model, cfg)
    model.print_trainable_parameters()
    params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=a.lr, weight_decay=0.0, betas=(0.9, 0.999))

    n = len(data)
    order = []
    rng = random.Random(a.seed)
    n_ep = math.ceil(a.epochs)
    for e in range(n_ep):
        idx = list(range(n))
        rng.shuffle(idx)
        order += idx
    total_examples = int(round(a.epochs * n))
    order = order[:total_examples]
    total_steps = math.ceil(total_examples / a.grad_accum)
    warm = int(a.warmup * total_steps) if a.warmup < 1 else int(a.warmup)
    warm = max(1, warm)

    def lr_at(step):
        if step < warm:
            return a.lr * (step + 1) / warm
        prog = (step - warm) / max(1, total_steps - warm)
        return a.lr * 0.5 * (1 + math.cos(math.pi * min(1.0, prog)))

    os.makedirs(a.out, exist_ok=True)
    ck = os.path.join(a.out, "resume")
    step = 0
    if os.path.exists(os.path.join(ck, "state.pt")):
        st = torch.load(os.path.join(ck, "state.pt"), map_location="cpu", weights_only=False)
        from safetensors.torch import load_file
        set_peft_model_state_dict(model, load_file(os.path.join(ck, "adapter_model.safetensors")))
        opt.load_state_dict(st["opt"])
        step = st["step"]
        print(f"resumed at step {step}", flush=True)

    model.train()
    t0 = time.time()
    tok_seen = 0
    while step < total_steps:
        batch = order[step * a.grad_accum:(step + 1) * a.grad_accum]
        for g in opt.param_groups:
            g["lr"] = lr_at(step)
        losses = []
        wsum = sum((a.pos_weight if flags[i] else 1.0) for i in batch)
        for i in batch:
            ex = data[i]
            ids = torch.tensor([ex["input_ids"]], device="cuda")
            k = int(sum(ex["completion_mask"]))
            out = model(input_ids=ids, logits_to_keep=k + 1, use_cache=False)
            logits = out.logits[0, :-1].float()          # predictions for the last k tokens
            labels = ids[0, -k:]
            if a.answer_weight != 1.0 and ex["n_ans"] < k:
                tw = torch.ones(k, device="cuda")
                tw[k - ex["n_ans"]:] = a.answer_weight
                ce = torch.nn.functional.cross_entropy(logits, labels, reduction="none")
                loss = (ce * tw).sum() / tw.sum()
            else:
                loss = torch.nn.functional.cross_entropy(logits, labels)
            w = (a.pos_weight if flags[i] else 1.0) / wsum
            (loss * w).backward()
            losses.append(loss.item())
            tok_seen += ids.shape[1]
            del out, logits, loss
        torch.nn.utils.clip_grad_norm_(params, 1.0)
        opt.step()
        opt.zero_grad(set_to_none=True)
        step += 1
        el = time.time() - t0
        print(f"step {step}/{total_steps} loss {sum(losses) / len(losses):.4f} lr {lr_at(step - 1):.2e} "
              f"{tok_seen / el:.0f} tok/s elapsed {el / 60:.1f} min mem {torch.cuda.max_memory_allocated() / 2**30:.1f}G",
              flush=True)
        if a.save_steps and step % a.save_steps == 0 and step < total_steps:
            model.save_pretrained(ck)
            torch.save({"opt": opt.state_dict(), "step": step}, os.path.join(ck, "state.pt.tmp"))
            os.replace(os.path.join(ck, "state.pt.tmp"), os.path.join(ck, "state.pt"))
    model.save_pretrained(a.out)
    with open(os.path.join(a.out, "train_args.json"), "w") as f:
        json.dump({**vars(a), "data_stats": stats}, f, indent=1)
    print("saved adapter to", a.out, flush=True)


if __name__ == "__main__":
    main()
