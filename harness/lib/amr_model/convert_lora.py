"""Copy a LoRA adapter directory with its tensor names in the other form. Only the safetensors header
changes: tensor bytes, adapter_config.json and every other top-level file are copied as they are.

    python3 -m amr_model.convert_lora SRC DST              # the names vLLM applies to Qwen3.5-9B (the default)
    python3 -m amr_model.convert_lora SRC DST --to hf      # the names PEFT expects on AutoModelForCausalLM

vLLM serves Qwen3.5-9B as Qwen3_5ForConditionalGeneration: an adapter must name its weights
base_model.model.model.language_model.layers.N... PEFT on AutoModelForCausalLM (Qwen3_5ForCausalLM) writes and reads
base_model.model.model.layers.N... amr_model's transformers engine (engines with hf) takes either form; vLLM refuses the
second one (amr_model.config.vllm_lora_problems), because it would load it and silently serve the base model.
DST must be a new or empty directory; SRC is never written.
"""
from __future__ import annotations

import argparse
import os
import sys

from amr_model.config import LORA_FILE, convert_lora, lora_tensor_names, vllm_lora_problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m amr_model.convert_lora", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", help="an adapter directory (adapter_config.json + adapter_model.safetensors)")
    ap.add_argument("dst", help="a new or empty directory")
    ap.add_argument("--to", choices=["vllm", "hf"], default="vllm")
    a = ap.parse_args(argv)
    src, dst = os.path.abspath(a.src), os.path.abspath(a.dst)
    names = lora_tensor_names(src)
    if names is None:
        print(f"{src}: no {LORA_FILE} (save the adapter as safetensors)", file=sys.stderr)
        return 2
    if os.path.realpath(src) == os.path.realpath(dst):
        print("SRC and DST are the same directory: give a new DST", file=sys.stderr)
        return 2
    if os.path.exists(dst) and (not os.path.isdir(dst) or os.listdir(dst)):
        print(f"{dst} exists and is not an empty directory", file=sys.stderr)
        return 2
    convert_lora(src, dst, a.to)
    new = lora_tensor_names(dst) or []
    if a.to == "vllm":
        problems = vllm_lora_problems(os.path.basename(src) or "adapter", dst)
        if problems:
            print("; ".join(problems), file=sys.stderr)
            return 1
    print(f"{dst}: {len(new)} tensors, {len(set(new) - set(names))} renamed to the {a.to} form "
          f"(e.g. {sorted(new)[0] if new else '-'})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
