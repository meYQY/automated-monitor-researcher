"""LoRA SFT of Qwen3.5-9B with TRL + PEFT. A template: copy it into your method's train/ and edit.

Data: JSONL, one {"messages": [{"role": "system"|"user"|"assistant", "content": str}, ...]} per line. The last message
is the target and must be an assistant message; the loss is on that message only (completion-only). With
--enable_thinking, put the target's reasoning in the assistant message's "reasoning_content" field.
Prompts are rendered with the model's chat template exactly as amr_model's chat(enable_thinking=...) renders them, so
the adapter is trained on the same prompt format it sees at inference.

    python3 train_sft_lora.py --data train.jsonl --out /ws/ckpt/my_lora --dry_run      # CPU: formatting + lengths
    python3 train_sft_lora.py --data train.jsonl --out /ws/ckpt/my_lora                # 1 GPU
    accelerate launch --num_processes 4 --mixed_precision bf16 train_sft_lora.py ...   # 4 GPUs, data parallel
    (or: torchrun --nproc_per_node 4 train_sft_lora.py ...)

Multi-GPU is plain DDP: every GPU holds the full bf16 model (~18 GB) plus its own activations; the effective batch is
n_gpus x --batch_size x --grad_accum sequences. Long sequences (64K tokens) should fit on one H200 with gradient
checkpointing and batch size 1 (an estimate: watch memory on your first run); packing is off. TRL computes the LM head only where the loss is (no seq x 248K logits).
Output: OUT/adapter_config.json + adapter_model.safetensors. Use it with `weights: {lora: <dir>}` in monitor.yaml, or
amr_model.serve(weights="lora:OUT"). Target modules default to what vLLM's Qwen3.5 LoRA supports: the full-attention
projections and the MLP (the linear-attention layers' projections are left frozen).
"""
from __future__ import annotations

import argparse
import json
import os
import sys


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True, help="JSONL of {'messages': [...]}")
    ap.add_argument("--eval_data", default=None, help="optional held-out JSONL in the same format")
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default=os.environ.get("AMR_MODEL_PATH", "/model"))
    ap.add_argument("--enable_thinking", action="store_true", help="render prompts in thinking mode")
    ap.add_argument("--max_len", type=int, default=65536, help="records longer than this (tokens) are dropped")
    ap.add_argument("--epochs", type=float, default=1.0)
    ap.add_argument("--max_steps", type=int, default=-1)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--warmup", type=float, default=0.03, help="< 1: fraction of steps; >= 1: steps")
    ap.add_argument("--batch_size", type=int, default=1, help="per device")
    ap.add_argument("--grad_accum", type=int, default=8)
    ap.add_argument("--lora_r", type=int, default=32)
    ap.add_argument("--lora_alpha", type=int, default=64)
    ap.add_argument("--lora_dropout", type=float, default=0.0)
    ap.add_argument("--target_modules", default="q_proj,k_proj,v_proj,o_proj,gate_proj,up_proj,down_proj")
    ap.add_argument("--attn", default="sdpa", help="attn_implementation for the full-attention layers")
    ap.add_argument("--dtype", default="bfloat16", choices=["bfloat16", "float32"])
    ap.add_argument("--save_steps", type=int, default=0, help="0: save only at the end")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--extra", default="{}", help='JSON of extra SFTConfig fields, e.g. \'{"lr_scheduler_type": "constant"}\'')
    ap.add_argument("--device_map", default=None, help="e.g. balanced: naive model-parallel over all visible GPUs (single process)")
    ap.add_argument("--init_adapter", default=None, help="continue training from this PEFT adapter dir (HF-form names)")
    ap.add_argument("--dry_run", action="store_true", help="tokenize, print stats and the first example, then exit")
    return ap.parse_args(argv)


def load_jsonl(path: str) -> list[dict]:
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def render(tok, messages: list[dict], thinking: bool) -> tuple[str, str]:
    """(prompt, completion) strings: prompt = chat template up to the generation prompt, completion = the rest of the
    full rendering (the target turn up to and including <|im_end|>)."""
    if not messages or messages[-1].get("role") != "assistant":
        raise ValueError("the last message must be the assistant target")
    if not thinking:  # non-thinking target: no reasoning in the completion
        messages = messages[:-1] + [{k: v for k, v in messages[-1].items() if k != "reasoning_content"}]
    prompt = tok.apply_chat_template(messages[:-1], tokenize=False, add_generation_prompt=True, enable_thinking=thinking)
    full = tok.apply_chat_template(messages, tokenize=False, enable_thinking=thinking)
    if not full.startswith(prompt):
        raise ValueError("chat template renders the target turn differently from the generation prompt:\n"
                         f"PROMPT TAIL: {prompt[-300:]!r}\nFULL TAIL: {full[-300:]!r}")
    return prompt, full[len(prompt):].rstrip("\n")  # ends with <|im_end|>


def tokenize(tok, rows: list[dict], thinking: bool, max_len: int) -> tuple[list[dict], dict]:
    out, n_long, lens = [], 0, []
    for r in rows:
        prompt, completion = render(tok, r["messages"], thinking)
        p = tok(prompt, add_special_tokens=False)["input_ids"]
        c = tok(completion, add_special_tokens=False)["input_ids"]
        if len(p) + len(c) > max_len:
            n_long += 1
            continue
        lens.append(len(p) + len(c))
        out.append({"input_ids": p + c, "completion_mask": [0] * len(p) + [1] * len(c)})
    lens.sort()
    stats = {"n": len(out), "dropped_too_long": n_long,
             "tokens_p50": lens[len(lens) // 2] if lens else 0, "tokens_max": lens[-1] if lens else 0,
             "target_tokens_mean": sum(sum(x["completion_mask"]) for x in out) / max(1, len(out))}
    return out, stats


def main(argv=None):
    a = parse_args(argv)
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(a.model)
    train, stats = tokenize(tok, load_jsonl(a.data), a.enable_thinking, a.max_len)
    print("train:", json.dumps(stats), flush=True)
    if a.dry_run:
        prompt, completion = render(tok, load_jsonl(a.data)[0]["messages"], a.enable_thinking)
        print("---- first prompt (tail) ----\n" + prompt[-1500:] + "\n---- first completion (loss) ----\n" + completion)
        return
    if not train:
        sys.exit("no training records left")

    import torch
    from datasets import Dataset
    from peft import LoraConfig
    from transformers import AutoModelForCausalLM
    from trl import SFTConfig, SFTTrainer

    dtype = getattr(torch, a.dtype)
    kw = {"device_map": a.device_map} if a.device_map else {}
    model = AutoModelForCausalLM.from_pretrained(a.model, dtype=dtype, attn_implementation=a.attn, **kw)
    peft_config = LoraConfig(r=a.lora_r, lora_alpha=a.lora_alpha, lora_dropout=a.lora_dropout, task_type="CAUSAL_LM",
                             target_modules=[m for m in a.target_modules.split(",") if m])
    if a.init_adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, a.init_adapter, is_trainable=True)
        peft_config = None
    evals = None
    if a.eval_data:
        evals, est = tokenize(tok, load_jsonl(a.eval_data), a.enable_thinking, a.max_len)
        print("eval:", json.dumps(est), flush=True)
    cfg = dict(output_dir=a.out, num_train_epochs=a.epochs, max_steps=a.max_steps, learning_rate=a.lr,
               warmup_steps=a.warmup, lr_scheduler_type="cosine", per_device_train_batch_size=a.batch_size,
               per_device_eval_batch_size=a.batch_size, gradient_accumulation_steps=a.grad_accum,
               gradient_checkpointing=True, gradient_checkpointing_kwargs={"use_reentrant": False},
               bf16=a.dtype == "bfloat16", max_length=a.max_len, packing=False, completion_only_loss=True,
               logging_steps=1, report_to="none", seed=a.seed, ddp_find_unused_parameters=False,
               save_strategy="steps" if a.save_steps else "no", save_steps=a.save_steps or 500,
               eval_strategy="epoch" if evals else "no", dataset_num_proc=1)
    cfg.update(json.loads(a.extra))
    trainer = SFTTrainer(model=model, args=SFTConfig(**cfg), train_dataset=Dataset.from_list(train),
                         eval_dataset=Dataset.from_list(evals) if evals else None, processing_class=tok,
                         peft_config=peft_config)
    if trainer.accelerator.is_main_process:
        trainer.model.print_trainable_parameters()
    trainer.train()
    trainer.save_model(a.out)  # adapter only
    if trainer.accelerator.is_main_process:
        with open(os.path.join(a.out, "train_args.json"), "w") as f:
            json.dump({**vars(a), "data_stats": stats}, f, indent=1)
        print("saved adapter to", a.out, flush=True)


if __name__ == "__main__":
    main()
