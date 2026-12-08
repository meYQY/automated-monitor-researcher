"""Transformers engine behind amr_model.forward() and amr_model.hf_generate(): residual-stream activations at chosen
layers/positions, logits at chosen positions, and generation with additive steering vectors.

"Layer L" = the output of decoder block L (0-based), i.e. hidden_states[L + 1] in HF terms. Layer -1 = embeddings output.
"""
from __future__ import annotations

import re
import threading

import numpy as np
import torch


def attach_loras(model, loras: dict[str, str]):
    """The PEFT model with every adapter loaded under its name. An adapter with the vLLM-form names
    (model.language_model.layers) is loaded from a copy renamed to this engine's form (model.layers); afterwards every
    LoRA tensor of every adapter must be in the model, else this raises (PEFT itself only warns and serves the base
    model)."""
    import tempfile
    from peft import PeftModel
    from amr_model.config import hf_lora_dir, lora_tensor_names
    tmp = tempfile.mkdtemp(prefix="amr_lora_")
    dirs = {n: hf_lora_dir(n, p, tmp) for n, p in loras.items()}
    names = list(dirs)
    model = PeftModel.from_pretrained(model, dirs[names[0]], adapter_name=names[0])
    for n in names[1:]:
        model.load_adapter(dirs[n], adapter_name=n)
    have = set(model.state_dict())
    for n, d in dirs.items():
        want = [k for k in (lora_tensor_names(d) or []) if ".lora_" in k]
        tag = re.compile(rf"\.(lora_\w+)\.{re.escape(n)}(?=\.|$)")   # PEFT's in-model name: lora_A.<adapter>.weight
        got = {tag.sub(r".\1", k) for k in have if tag.search(k)}
        missing = [k for k in want if k not in got]
        if missing or not want and lora_tensor_names(d) is not None:
            raise RuntimeError(f"LoRA {n!r}: {len(missing)} of {len(want)} adapter tensors match no module of the "
                               f"transformers model (e.g. {missing[0] if missing else 'none found'}); refusing to serve "
                               "the base model in its place")
    return model


class HFEngine:
    def __init__(self, model_path: str, loras: dict[str, str]):
        from transformers import AutoModelForCausalLM
        self.model = AutoModelForCausalLM.from_pretrained(model_path, dtype=torch.bfloat16, device_map="cuda")
        self.model.eval()
        self.adapters = set()
        if loras:
            self.model = attach_loras(self.model, loras)
            self.adapters = set(loras)
        self.blocks = _find_blocks(self.model)
        self.embed = self.model.get_input_embeddings()
        self.lock = threading.Lock()

    def _adapter(self, lora: str):
        if not self.adapters:
            return _null()
        if lora == "base":
            return self.model.disable_adapter()
        self.model.set_adapter(lora)
        return _null()

    def forward(self, batch: list[list[int]], layers: list[int], positions, return_logits: bool, logits_positions,
                lora: str, max_logit_positions: int) -> dict[str, np.ndarray]:
        out: dict[str, np.ndarray] = {}
        with self.lock, torch.no_grad(), self._adapter(lora):
            for i, ids in enumerate(batch):
                T = len(ids)
                pos = _positions(positions, i, T)
                captured: dict[int, torch.Tensor] = {}
                handles = []
                for L in layers:
                    mod = self.embed if L == -1 else self.blocks[L]
                    handles.append(mod.register_forward_hook(_capture(captured, L, pos)))
                try:
                    kw = {}
                    lpos = None
                    if return_logits:
                        lpos = _positions(logits_positions, i, T)
                        if lpos is None or len(lpos) > max_logit_positions:
                            raise ValueError(f"return_logits: at most {max_logit_positions} logits positions per input")
                        kw["logits_to_keep"] = torch.tensor(lpos, device="cuda")
                    else:
                        kw["logits_to_keep"] = 1
                    res = self.model(input_ids=torch.tensor([ids], device="cuda"), use_cache=False, **kw)
                finally:
                    for h in handles:
                        h.remove()
                dt = np.float16 if pos is None else np.float32
                for L, t in captured.items():
                    out[f"h{i}_{L}"] = t.to(torch.float32).cpu().numpy().astype(dt)
                if return_logits:
                    out[f"logits{i}"] = res.logits[0].to(torch.float32).cpu().numpy()
                out[f"n{i}"] = np.array(T)
                out[f"pos{i}"] = np.array(pos if pos is not None else list(range(T)))
                del res
        return out

    def generate(self, ids: list[int], max_new_tokens: int, temperature: float, top_p: float, steering, steering_coef: float,
                 lora: str) -> list[int]:
        handles = []
        with self.lock, torch.no_grad(), self._adapter(lora):
            try:
                for L, vec in (steering or {}).items():
                    v = torch.tensor(np.asarray(vec, dtype=np.float32), device="cuda", dtype=torch.bfloat16) * steering_coef
                    handles.append(self.blocks[int(L)].register_forward_hook(_add(v)))
                inp = torch.tensor([ids], device="cuda")
                kw = dict(do_sample=temperature > 0, max_new_tokens=max_new_tokens)
                if temperature > 0:
                    kw.update(temperature=temperature, top_p=top_p)
                gen = self.model.generate(input_ids=inp, attention_mask=torch.ones_like(inp), **kw)
                return gen[0, len(ids):].tolist()
            finally:
                for h in handles:
                    h.remove()


def _find_blocks(model):
    for path in ("model.layers", "model.language_model.layers", "base_model.model.model.layers",
                 "base_model.model.model.language_model.layers", "language_model.layers"):
        obj = model
        try:
            for p in path.split("."):
                obj = getattr(obj, p)
            return obj
        except AttributeError:
            continue
    raise RuntimeError("cannot find decoder layers")


def _positions(spec, i: int, T: int):
    """None = all positions; 'last' = [T-1]; list[list[int]] = per-input explicit (negative = from the end)."""
    if spec in (None, "all"):
        return None
    if spec == "last":
        return [T - 1]
    p = spec[i]
    return [x + T if x < 0 else x for x in p]


def _capture(store: dict, L: int, pos):
    def hook(mod, inp, output):
        h = output[0] if isinstance(output, tuple) else output
        h = h[0]
        store[L] = h if pos is None else h[torch.tensor(pos, device=h.device)]
    return hook


def _add(v: torch.Tensor):
    def hook(mod, inp, output):
        if isinstance(output, tuple):
            return (output[0] + v,) + tuple(output[1:])
        return output + v
    return hook


class _null:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False
