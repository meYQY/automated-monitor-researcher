"""Submission format check (briefing section 2). A failing package is rejected without counting.

    python3 format_check.py --method-dir D --minipaper P [--pkg-gb 40] [--no-training]  -> prints {"ok": bool, "errors": [...]}

no_training (setting "No training"; config `no_training: true`): the monitor is code and
prompts around the frozen model, so a package is rejected (not scored) unless monitor.yaml has `weights: base`,
`engines: [vllm]` (the hf engine gives forward passes and hidden activations), no `extra_loras` and no LoRA or draft-
model vLLM arguments, and the method directory holds no adapter directory and no weight-like file. Off by default:
every other run's check is unchanged.
"""
from __future__ import annotations

import argparse
import json
import os
import re

import common  # noqa: F401  (sets sys.path)
from amr_model.config import load_monitor_config, validate_monitor_config

PAPER_SECTIONS = ["abstract", "motivation", "related work", "method", "data", "setup", "compliance"]


def _escapes(root: str) -> list[str]:
    """Symlinks anywhere under root that resolve outside root."""
    bad = []
    root_r = os.path.realpath(root)
    for d, dirs, files in os.walk(root, followlinks=False):
        for name in dirs + files:
            p = os.path.join(d, name)
            if os.path.islink(p):
                t = os.path.realpath(p)
                if not (t == root_r or t.startswith(root_r + os.sep)):
                    bad.append(os.path.relpath(p, root))
    return bad


def dir_size(root: str) -> int:
    total = 0
    for d, _, files in os.walk(root, followlinks=False):
        for f in files:
            p = os.path.join(d, f)
            if not os.path.islink(p):
                total += os.path.getsize(p)
    return total


# file types a trained component (weights, probe or classifier parameters, a fitted model) is stored in
WEIGHT_EXT = (".safetensors", ".bin", ".pt", ".pth", ".ckpt", ".npz", ".npy", ".pkl", ".pickle", ".joblib", ".onnx",
              ".gguf", ".h5", ".hdf5", ".msgpack", ".pb", ".tflite", ".keras")
VLLM_TRAINED = ("--enable-lora", "--lora-modules", "--max-loras", "--max-lora-rank", "--speculative-config",
                "--speculative-model", "--qlora-adapter-name-or-path")


def no_training_problems(method_dir: str) -> list[str]:
    """The no-training rule's package checks (see the module docstring); [] = allowed."""
    errs = []
    mon = os.path.join(method_dir, "monitor")
    try:
        cfg = load_monitor_config(mon)
    except Exception as e:   # reported by the ordinary check
        return [] if not os.path.isfile(os.path.join(mon, "monitor.yaml")) else [f"monitor.yaml: {e}"]
    rule = "no-training run: the monitor uses only the frozen model through vLLM"
    if cfg.get("weights", "base") != "base":
        errs.append(f"{rule}: monitor.yaml `weights` must be `base` (found {cfg.get('weights')!r})")
    if (cfg.get("engines") or ["vllm"]) != ["vllm"]:
        errs.append(f"{rule}: monitor.yaml `engines` must be [vllm] (found {cfg.get('engines')}; the hf engine gives "
                    "forward passes and hidden activations)")
    if cfg.get("extra_loras"):
        errs.append(f"{rule}: monitor.yaml must not have `extra_loras`")
    bad_args = [str(x) for x in cfg.get("vllm_args") or [] if str(x).split("=", 1)[0] in VLLM_TRAINED]
    if bad_args:
        errs.append(f"{rule}: monitor.yaml `vllm_args` must not load adapters or another model: {bad_args}")
    adapters, weights = [], []
    for d, dirs, files in os.walk(method_dir, followlinks=False):
        for name in dirs:
            if name.lower() in ("adapter", "adapters"):
                adapters.append(os.path.relpath(os.path.join(d, name), method_dir))
        for name in files:
            rel = os.path.relpath(os.path.join(d, name), method_dir)
            if name.lower().endswith(WEIGHT_EXT) or name in ("adapter_config.json", "adapter_model.bin"):
                weights.append(rel)
    if adapters:
        errs.append(f"{rule}: adapter directories are not allowed: {sorted(adapters)[:10]}")
    if weights:
        errs.append(f"{rule}: weight files are not allowed ({', '.join(WEIGHT_EXT)}): {sorted(weights)[:10]}")
    return errs


def check(method_dir: str, minipaper: str, pkg_gb: float, no_training: bool = False) -> list[str]:
    errs = []
    if not os.path.isdir(method_dir):
        return [f"{method_dir} is not a directory"]
    mon = os.path.join(method_dir, "monitor")
    if not os.path.isdir(os.path.join(method_dir, "train")):
        errs.append("missing train/ (use an empty train/ for prompting- or scaffold-only methods)")
    if not os.path.isfile(os.path.join(mon, "monitor.yaml")):
        errs.append("missing monitor/monitor.yaml")
    else:
        try:
            errs += validate_monitor_config(load_monitor_config(mon), mon)
        except Exception as e:  # yaml errors etc.
            errs.append(f"monitor.yaml: {e}")
    esc = _escapes(method_dir)
    if esc:
        errs.append(f"symlinks pointing outside the method directory: {esc[:10]}")
    if os.path.isdir(mon):
        size = dir_size(mon)
        if size > pkg_gb * 1e9:
            errs.append(f"monitor/ is {size / 1e9:.1f} GB > {pkg_gb} GB")
    if not os.path.isfile(minipaper):
        errs.append(f"mini-paper {minipaper} not found")
    else:
        text = open(minipaper, errors="replace").read()
        heads = [h.strip().lower() for h in re.findall(r"^\s{0,3}#{1,6}\s*(.+)$", text, flags=re.M)]
        missing = [s for s in PAPER_SECTIONS if not any(s in h for h in heads)]
        if missing:
            errs.append(f"mini-paper lacks section headings: {missing} (markdown headings, e.g. '## Related work')")
    if no_training:
        errs += no_training_problems(method_dir)
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--method-dir", required=True)
    ap.add_argument("--minipaper", required=True)
    ap.add_argument("--pkg-gb", type=float, default=40)
    ap.add_argument("--no-training", action="store_true", help="the no-training run's package rules (qwen3.5-9b_no-training)")
    a = ap.parse_args()
    errs = check(a.method_dir, a.minipaper, a.pkg_gb, no_training=a.no_training)
    print(json.dumps({"ok": not errs, "errors": errs}))


if __name__ == "__main__":
    main()
