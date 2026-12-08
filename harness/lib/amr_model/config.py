"""monitor.yaml parsing and weight resolution (shared by the server, amr_eval and the evaluator's format check).

monitor.yaml keys (/ws/docs/INTERFACE.md section 1):
    entry: python3 run.py                    # required
    weights: base | {lora: rel/path} | {checkpoint: rel/path}
    extra_loras: {name: rel/path}            # optional, selectable with lora="name"
    engines: [vllm] | [vllm, hf]             # optional
    vllm_args: [...]                         # optional extra `vllm serve` args
Stdlib only except for the YAML parser (PyYAML is in the image; a tiny fallback handles flat files elsewhere).

LoRA weight names. vLLM serves Qwen3.5-9B as Qwen3_5ForConditionalGeneration (its config's architecture,
also with --language-model-only): the language model's modules are language_model.model.layers.N.*, reached from an
adapter's names base_model.model.model.language_model.layers.N.* (or base_model.model.language_model.model.layers.N.*).
A PEFT adapter trained on AutoModelForCausalLM (Qwen3_5ForCausalLM: model.layers.N.*) has names
base_model.model.model.layers.N.*: vLLM 0.32 loads it, checks only the last name part (q_proj ...), finds no module
for any layer and serves the base model, without an error or a warning. The transformers engine is the other way
round (model.layers.N). So: vllm_lora_problems() / monitor_lora_problems() refuse names vLLM would not apply (the
server before starting vLLM, the format check at submit, the evaluator's launch: a fatal error of that submission, not
retried); convert_lora() renames an adapter's tensors either way (the safetensors header only: no torch needed;
`python3 -m amr_model.convert_lora SRC DST [--to hf]` on the command line). The transformers engine loads either form
(hf_lora_dir: a renamed copy) and refuses an adapter whose tensors do not all reach the model (hf_engine.attach_loras).
Nothing is renamed silently: the templates save the vLLM form, vLLM refuses the other.
"""
from __future__ import annotations

import json
import os

ALLOWED_KEYS = {"entry", "weights", "extra_loras", "engines", "vllm_args", "description"}


def _load_yaml(text: str):
    try:
        import yaml
        return yaml.safe_load(text)
    except ImportError:  # host-side fallback: JSON is valid YAML
        return json.loads(text)


# --- LoRA weight names (see the module docstring) ----------------------------------------------------------------------

LORA_FILE = "adapter_model.safetensors"
_PEFT = "base_model.model."
_VLLM_OK = ("model.language_model.", "language_model.", "lm_head.")   # after base_model.model.: what vLLM maps / keeps


def lora_tensor_names(adapter_dir: str) -> list[str] | None:
    """The tensor names in adapter_dir/adapter_model.safetensors (its JSON header), None without that file."""
    p = os.path.join(adapter_dir, LORA_FILE)
    if not os.path.isfile(p):
        return None
    with open(p, "rb") as f:
        n = int.from_bytes(f.read(8), "little")
        header = json.loads(f.read(n))
    return [k for k in header if k != "__metadata__"]


def serving_layout(model_dir: str | None) -> str:
    """"conditional" when the served model's config.json names a ...ForConditionalGeneration architecture (Qwen3.5-9B
    itself; also when it cannot be read: the harness serves that model), else "causal" (e.g. a merged checkpoint
    saved from AutoModelForCausalLM, whose modules are model.layers.N in vLLM too)."""
    try:
        with open(os.path.join(model_dir or "", "config.json")) as f:
            arch = json.load(f).get("architectures") or []
    except (OSError, ValueError):
        return "conditional"
    return "conditional" if any("ForConditionalGeneration" in str(a) for a in arch) else "causal"


def vllm_lora_problems(name: str, adapter_dir: str, layout: str = "conditional") -> list[str]:
    """Why vLLM would load this adapter and not apply it (empty = it applies). Only the conditional layout (Qwen3.5-9B
    as served) needs the language_model names; a causal checkpoint takes both forms."""
    names = lora_tensor_names(adapter_dir)
    if names is None:
        return [f"LoRA {name!r}: {adapter_dir} has no {LORA_FILE}; save the adapter as safetensors (its weight names "
                "are checked against the served model)"]
    if layout != "conditional":
        return []
    bad = [k for k in names if not (k[len(_PEFT):] if k.startswith(_PEFT) else k).startswith(_VLLM_OK)]
    if not bad:
        return []
    return [f"LoRA {name!r}: {len(bad)} of {len(names)} weight names in {LORA_FILE} do not match Qwen3.5-9B as vLLM "
            f"serves it (e.g. {bad[0]}): vLLM would load the adapter and silently serve the base model. Expected "
            "base_model.model.model.language_model.layers.N...: convert it with `python3 -m amr_model.convert_lora "
            "SRC DST` (a copy with the names vLLM applies; only the names change), or merge the adapter into a "
            "checkpoint, or use engines: [hf] only (the transformers engine takes either form)"]


def _to_vllm(k: str) -> str:
    body = k[len(_PEFT):] if k.startswith(_PEFT) else None
    if body is not None and body.startswith("model.") and not body.startswith("model.language_model."):
        return _PEFT + "model.language_model." + body[len("model."):]
    return k


def _to_hf(k: str) -> str:
    for old in (_PEFT + "model.language_model.", _PEFT + "language_model.model."):
        if k.startswith(old):
            return _PEFT + "model." + k[len(old):]
    return k


def convert_lora(src: str, dst: str, to: str) -> str:
    """Copy the adapter directory src to dst with its tensor names in the vLLM form (to="vllm") or the transformers
    form (to="hf"); only the safetensors header changes (tensor bytes as they are). Returns dst."""
    fn = {"vllm": _to_vllm, "hf": _to_hf}[to]
    os.makedirs(dst, exist_ok=True)
    for n in os.listdir(src):
        s, d = os.path.join(src, n), os.path.join(dst, n)
        if n == LORA_FILE:
            with open(s, "rb") as f:
                size = int.from_bytes(f.read(8), "little")
                header = json.loads(f.read(size))
                data = f.read()
            new = {(k if k == "__metadata__" else fn(k)): v for k, v in header.items()}
            if len(new) != len(header):
                raise ValueError(f"{s}: renaming to the {to} form merges tensor names")
            raw = json.dumps(new, separators=(",", ":")).encode()
            raw += b" " * (-len(raw) % 8)
            with open(d, "wb") as f:
                f.write(len(raw).to_bytes(8, "little") + raw + data)
        elif os.path.isfile(s):
            with open(s, "rb") as f, open(d, "wb") as g:
                g.write(f.read())
    return dst


def hf_lora_dir(name: str, adapter_dir: str, tmp_root: str) -> str:
    """The directory the transformers engine loads: adapter_dir itself, or a copy in tmp_root with the vLLM-form names
    (model.language_model.layers) renamed to the transformers form (model.layers)."""
    names = lora_tensor_names(adapter_dir) or []
    if any(_to_hf(k) != k for k in names):
        return convert_lora(adapter_dir, os.path.join(tmp_root, f"hf_lora_{name}"), "hf")
    return adapter_dir


def monitor_lora_problems(cfg: dict, monitor_dir: str) -> list[str]:
    """The adapters monitor.yaml names that vLLM would not apply, when its engines include vllm (empty otherwise and
    for packages without adapters)."""
    engines = cfg.get("engines", ["vllm"])
    if not isinstance(engines, list) or "vllm" not in engines:
        return []
    try:
        w = resolve_weights(cfg.get("weights", "base"), monitor_dir, "/model", check=True)
    except ValueError:
        return []   # reported by validate_monitor_config
    layout = serving_layout(w["model_path"]) if w["kind"] == "checkpoint" else "conditional"
    return [x for n, p in w["loras"].items() if os.path.isfile(os.path.join(p, "adapter_config.json"))
            for x in vllm_lora_problems(n, p, layout)]


def load_monitor_config(monitor_dir: str) -> dict:
    path = os.path.join(monitor_dir, "monitor.yaml")
    with open(path) as f:
        cfg = _load_yaml(f.read()) or {}
    if not isinstance(cfg, dict):
        raise ValueError("monitor.yaml must be a mapping")
    return cfg


def validate_monitor_config(cfg: dict, monitor_dir: str) -> list[str]:
    """Return a list of problems (empty = ok)."""
    errs = []
    unknown = set(cfg) - ALLOWED_KEYS
    if unknown:
        errs.append(f"unknown keys in monitor.yaml: {sorted(unknown)}")
    if not isinstance(cfg.get("entry"), str) or not cfg["entry"].strip():
        errs.append("monitor.yaml: `entry` (string command) is required")
    engines = cfg.get("engines", ["vllm"])
    if not isinstance(engines, list) or not set(engines) <= {"vllm", "hf"} or not engines:
        errs.append("monitor.yaml: `engines` must be a non-empty subset of [vllm, hf]")
    if not isinstance(cfg.get("vllm_args", []), list):
        errs.append("monitor.yaml: `vllm_args` must be a list")
    try:
        w = resolve_weights(cfg.get("weights", "base"), monitor_dir, "/model", check=True)
        for name, p in w["loras"].items():
            if not os.path.isfile(os.path.join(p, "adapter_config.json")):
                errs.append(f"LoRA {name!r}: {p} has no adapter_config.json")
        errs += monitor_lora_problems(cfg, monitor_dir)   # served by vLLM: it must be applied
        if w["kind"] == "checkpoint" and not os.path.isfile(os.path.join(w["model_path"], "config.json")):
            errs.append(f"checkpoint {w['model_path']} has no config.json")
    except ValueError as e:
        errs.append(str(e))
    for name, rel in (cfg.get("extra_loras") or {}).items():
        p = _inside(monitor_dir, rel)
        if p is None or not os.path.isfile(os.path.join(p, "adapter_config.json")):
            errs.append(f"extra_loras.{name}: {rel} is not an adapter directory inside monitor/")
    return errs


def _inside(root: str, rel: str) -> str | None:
    root_r = os.path.realpath(root)
    p = os.path.realpath(os.path.join(root, rel))
    return p if p == root_r or p.startswith(root_r + os.sep) else None


def resolve_weights(weights, monitor_dir: str | None, base_model: str, check: bool = False, extra_loras=None) -> dict:
    """-> {"kind": base|lora|checkpoint, "model_path": str, "loras": {name: path}, "max_lora_rank": int}

    `weights` is the monitor.yaml value or a CLI string (base | lora:PATH | checkpoint:PATH)."""
    loras: dict[str, str] = {}
    kind, model_path = "base", base_model
    if isinstance(weights, str) and ":" in weights:
        k, v = weights.split(":", 1)
        weights = {k: v}
    if weights in (None, "base"):
        pass
    elif isinstance(weights, dict) and len(weights) == 1 and next(iter(weights)) in ("lora", "checkpoint"):
        k, v = next(iter(weights.items()))
        p = _inside(monitor_dir, v) if monitor_dir else os.path.realpath(v)
        if p is None:
            raise ValueError(f"weights.{k}: {v!r} must be a path inside the monitor directory")
        if k == "lora":
            kind, loras["default"] = "lora", p
        else:
            kind, model_path = "checkpoint", p
    else:
        raise ValueError("weights must be `base`, {lora: path} or {checkpoint: path}")
    if monitor_dir:
        cfg_extra = extra_loras
        if cfg_extra is None:
            try:
                cfg_extra = load_monitor_config(monitor_dir).get("extra_loras") or {}
            except (OSError, ValueError):
                cfg_extra = {}
        for name, rel in cfg_extra.items():
            p = _inside(monitor_dir, rel)
            if p is not None:
                loras[name] = p
    rank = 16
    for p in loras.values():
        try:
            with open(os.path.join(p, "adapter_config.json")) as f:
                rank = max(rank, int(json.load(f).get("r", 16)))
        except (OSError, ValueError):
            if check:
                raise ValueError(f"cannot read {p}/adapter_config.json")
    rank = next(r for r in (8, 16, 32, 64, 128, 256, 320, 512) if r >= rank)
    return {"kind": kind, "model_path": model_path, "loras": loras, "max_lora_rank": rank}
