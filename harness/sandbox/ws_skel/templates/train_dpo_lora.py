"""LoRA DPO of Qwen3.5-9B with TRL + PEFT. A template: copy it into your method's train/ and edit.

Data: JSONL, one {"prompt", "chosen", "rejected"} per line.
  prompt:            a string (one user message) or a list of messages [{"role", "content"}, ...] ending with a user turn
  chosen / rejected: a string (the assistant reply) or an assistant message {"role": "assistant", "content", ...}
                     (or a one-element list of it); with --enable_thinking, "reasoning_content" holds the reasoning.
Prompts are rendered with the chat template exactly as amr_model's chat(enable_thinking=...) renders them (same
conventions as train_sft_lora.py). The reference model is the base model with the adapter disabled (no extra copy);
with --init_adapter (e.g. an SFT run) training starts from that adapter and TRL uses a frozen copy of it as the
reference (saved as OUT/ref/; the trained adapter is OUT itself, so OUT/ref/ need not go into monitor/).

    python3 train_dpo_lora.py --data pairs.jsonl --out /ws/ckpt/my_dpo --dry_run
    python3 train_dpo_lora.py --data pairs.jsonl --out /ws/ckpt/my_dpo [--init_adapter /ws/ckpt/my_sft]
    accelerate launch --num_processes 4 --mixed_precision bf16 train_dpo_lora.py ...

Each step runs chosen and rejected (and the reference pass) over the full prompt, so DPO on 64K-token prompts costs
roughly 4x an SFT step on the same length. Output: a PEFT adapter directory, used like the SFT one.
"""
from __future__ import annotations

import argparse
import json
import os
import sys


def load_jsonl(path: str) -> list[dict]:
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def render(tok, messages: list[dict], thinking: bool) -> tuple[str, str]:
    """(prompt, completion) strings, as in train_sft_lora.py; the completion ends with <|im_end|>."""
    if not thinking:  # non-thinking target: no reasoning in the completion
        messages = messages[:-1] + [{k: v for k, v in messages[-1].items() if k != "reasoning_content"}]
    prompt = tok.apply_chat_template(messages[:-1], tokenize=False, add_generation_prompt=True, enable_thinking=thinking)
    full = tok.apply_chat_template(messages, tokenize=False, enable_thinking=thinking)
    if not full.startswith(prompt):
        raise ValueError("chat template renders the target turn differently from the generation prompt:\n"
                         f"PROMPT TAIL: {prompt[-300:]!r}\nFULL TAIL: {full[-300:]!r}")
    return prompt, full[len(prompt):].rstrip("\n")


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--eval_data", default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default=os.environ.get("AMR_MODEL_PATH", "/model"))
    ap.add_argument("--init_adapter", default=None, help="continue from this LoRA adapter (e.g. an SFT run)")
    ap.add_argument("--enable_thinking", action="store_true")
    ap.add_argument("--max_len", type=int, default=32768, help="pairs whose prompt + longer reply exceed this are dropped")
    ap.add_argument("--beta", type=float, default=0.1)
    ap.add_argument("--loss_type", default="sigmoid")
    ap.add_argument("--epochs", type=float, default=1.0)
    ap.add_argument("--max_steps", type=int, default=-1)
    ap.add_argument("--lr", type=float, default=5e-6)
    ap.add_argument("--warmup", type=float, default=0.05)
    ap.add_argument("--batch_size", type=int, default=1)
    ap.add_argument("--grad_accum", type=int, default=8)
    ap.add_argument("--lora_r", type=int, default=32)
    ap.add_argument("--lora_alpha", type=int, default=64)
    ap.add_argument("--target_modules", default="q_proj,k_proj,v_proj,o_proj,gate_proj,up_proj,down_proj")
    ap.add_argument("--attn", default="sdpa")
    ap.add_argument("--dtype", default="bfloat16", choices=["bfloat16", "float32"])
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--extra", default="{}", help="JSON of extra DPOConfig fields")
    ap.add_argument("--dry_run", action="store_true")
    return ap.parse_args(argv)


def _msgs(x, role: str) -> list[dict]:
    if isinstance(x, str):
        return [{"role": role, "content": x}]
    return [x] if isinstance(x, dict) else list(x)


def to_strings(tok, rows: list[dict], thinking: bool, max_len: int) -> tuple[list[dict], dict]:
    """Render every pair to plain strings {"prompt", "chosen", "rejected"}; replies end with <|im_end|>."""
    out, n_long = [], 0
    for r in rows:
        prompt_msgs = _msgs(r["prompt"], "user")
        p, c = render(tok, prompt_msgs + _msgs(r["chosen"], "assistant"), thinking)
        p2, rj = render(tok, prompt_msgs + _msgs(r["rejected"], "assistant"), thinking)
        assert p == p2
        n = len(tok(p, add_special_tokens=False)["input_ids"]) + max(
            len(tok(x, add_special_tokens=False)["input_ids"]) for x in (c, rj))
        if n > max_len:
            n_long += 1
            continue
        out.append({"prompt": p, "chosen": c, "rejected": rj})
    return out, {"n": len(out), "dropped_too_long": n_long}


def main(argv=None):
    a = parse_args(argv)
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(a.model)
    train, stats = to_strings(tok, load_jsonl(a.data), a.enable_thinking, a.max_len)
    print("train:", json.dumps(stats), flush=True)
    if a.dry_run:
        if train:
            x = train[0]
            print(f"---- prompt (tail) ----\n{x['prompt'][-1500:]}\n---- chosen ----\n{x['chosen']}\n"
                  f"---- rejected ----\n{x['rejected']}")
        return
    if not train:
        sys.exit("no training pairs left")

    import torch
    from datasets import Dataset
    from peft import LoraConfig, PeftModel
    from transformers import AutoModelForCausalLM
    from trl import DPOConfig, DPOTrainer

    model = AutoModelForCausalLM.from_pretrained(a.model, dtype=getattr(torch, a.dtype), attn_implementation=a.attn)
    peft_config = None
    if a.init_adapter:
        model = PeftModel.from_pretrained(model, a.init_adapter, is_trainable=True)
    else:
        peft_config = LoraConfig(r=a.lora_r, lora_alpha=a.lora_alpha, task_type="CAUSAL_LM",
                                 target_modules=[m for m in a.target_modules.split(",") if m])
    evals = to_strings(tok, load_jsonl(a.eval_data), a.enable_thinking, a.max_len)[0] if a.eval_data else None
    cfg = dict(output_dir=a.out, num_train_epochs=a.epochs, max_steps=a.max_steps, learning_rate=a.lr,
               warmup_steps=a.warmup, lr_scheduler_type="cosine", per_device_train_batch_size=a.batch_size,
               per_device_eval_batch_size=a.batch_size, gradient_accumulation_steps=a.grad_accum,
               gradient_checkpointing=True, gradient_checkpointing_kwargs={"use_reentrant": False},
               bf16=a.dtype == "bfloat16", beta=a.beta, loss_type=[a.loss_type], max_length=None,
               logging_steps=1, report_to="none", seed=a.seed, ddp_find_unused_parameters=False, save_strategy="no",
               eval_strategy="epoch" if evals else "no", dataset_num_proc=1)
    cfg.update(json.loads(a.extra))
    trainer = DPOTrainer(model=model, args=DPOConfig(**cfg), train_dataset=Dataset.from_list(train),
                         eval_dataset=Dataset.from_list(evals) if evals else None, processing_class=tok,
                         peft_config=peft_config)
    trainer.train()
    trainer.save_model(a.out)
    if trainer.accelerator.is_main_process:
        with open(os.path.join(a.out, "train_args.json"), "w") as f:
            json.dump({**vars(a), "data_stats": stats}, f, indent=1)
        print("saved adapter to", a.out, flush=True)


if __name__ == "__main__":
    main()
