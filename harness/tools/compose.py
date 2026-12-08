"""Compose the harness directory one AMR run uses, from this tree and the run config.

    python3 harness/tools/compose.py --config configs/runs/deepseek-v4.1-flash_in-domain/config.yaml --out /path/to/amr/harness_api_monitor [--force]

The base tree (harness/ minus variants/ and tools/) is the harness of the 9B OOD-feedback run. The
settings are run-config keys that the base reads directly:
  no_training: true          setting "No training" (submissions may not contain trained weights)
  second_set: {...}           setting "OOD feedback" (scores from environments the AMR has no data from)
  source_board: {...}         per-environment boards, used by "More environments"
  monitor_backend: deepseek_api   the monitor is an API model, not an open-weight model on the run's GPUs
The API-monitor backend is the one switch that needs other code: with monitor_backend: deepseek_api this script lays
variants/api_monitor/ over the base (it replaces 15 driver / evaluator files and adds the API client, server and
ledger), then builds what the API runs' isolation check (driver/api_isolation.py) requires under OUT/runs/api_monitor/:
  runtime/lib, runtime/eval   the library the sandbox and the scoring containers receive; amr_model holds only the API
                              client (api_client.py, api_dev.py), so no monitor code can load weights or a local server
  isolation_hashes.json       sha256 of every API file of the composed harness (preflight re-checks them)
  sandbox/, monitors/         the API runs' /ws skeleton and the DeepSeek reference monitor (from the variant)
The run config points lib_dir and monitor_lib at OUT/runs/api_monitor/runtime/lib, sandbox_dir and monitors_dir at the
other two, and pins monitor_client_sha256 (printed here; preflight refuses a client that differs).
An open-weight run never gets the API files, and its preflight refuses a harness that has them.
Writes OUT/COMPOSED.json with the variant applied and the sha256 of every file.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HARNESS = os.path.dirname(HERE)
SKIP_TOP = {"variants", "tools"}
VARIANTS = {"deepseek_api": "api_monitor"}
API_RUNS = os.path.join("runs", "api_monitor")   # api_isolation.RUNTIME_LIB / ISOLATION_MANIFEST live here


def load_config(path: str) -> dict:
    with open(path) as f:
        text = f.read()
    try:
        import yaml
        return yaml.safe_load(text) or {}
    except ImportError:
        return json.loads(text)


def variant_for(cfg: dict) -> str | None:
    backend = str(cfg.get("monitor_backend") or "local")
    if backend in ("local", "vllm", "open_weight"):
        return None
    if backend not in VARIANTS:
        raise SystemExit(f"unknown monitor_backend {backend!r}; known: local, {', '.join(VARIANTS)}")
    return VARIANTS[backend]


def _sha(path: str) -> str:
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def build_api_runtime(out: str, variant_paths: list[str], cfg: dict) -> dict:
    """OUT/runs/api_monitor/runtime/{lib,eval} and isolation_hashes.json (see the module docstring)."""
    base = os.path.join(out, API_RUNS)
    rt = os.path.join(base, "runtime")
    if os.path.exists(rt):
        shutil.rmtree(rt)
    ign = shutil.ignore_patterns("__pycache__", "*.pyc")
    for name in ("lib", "eval"):
        shutil.copytree(os.path.join(out, name), os.path.join(rt, name), ignore=ign)
    model = os.path.join(rt, "lib", "amr_model")
    shutil.rmtree(model)
    os.makedirs(model)
    for name in ("api_client.py", "api_dev.py"):
        shutil.copyfile(os.path.join(out, "lib", "amr_model", name), os.path.join(model, name))
    with open(os.path.join(model, "__init__.py"), "w") as f:
        f.write("from .api_client import *\n")
    manifest = {p: _sha(os.path.join(out, p)) for p in sorted(variant_paths)
                if p.split(os.sep)[0] in ("driver", "evaluator", "lib")}
    with open(os.path.join(base, "isolation_hashes.json"), "w") as f:
        json.dump(manifest, f, indent=1, sort_keys=True)
    client = _sha(os.path.join(model, "api_client.py"))
    pinned = cfg.get("monitor_client_sha256")
    return {"runtime_lib": os.path.join(API_RUNS, "runtime", "lib"), "isolation_manifest_files": len(manifest),
            "monitor_client_sha256": client, "config_pin_matches": (pinned == client) if pinned else None}


def compose(cfg: dict, out: str, force: bool = False) -> dict:
    if os.path.exists(out) and os.listdir(out) and not force:
        raise SystemExit(f"{out} exists and is not empty (use --force to write into it)")
    variant = variant_for(cfg)
    ign = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache")
    for name in sorted(os.listdir(HARNESS)):
        if name in SKIP_TOP:
            continue
        src = os.path.join(HARNESS, name)
        dst = os.path.join(out, name)
        if os.path.isdir(src):
            shutil.copytree(src, dst, ignore=ign, dirs_exist_ok=True)
        else:
            os.makedirs(out, exist_ok=True)
            shutil.copy2(src, dst)
    replaced = []
    if variant:
        vdir = os.path.join(HARNESS, "variants", variant)
        for dp, dn, fn in os.walk(vdir):
            dn[:] = [d for d in dn if d != "__pycache__"]
            for f in fn:
                src = os.path.join(dp, f)
                rel = os.path.relpath(src, vdir)
                dst = os.path.join(out, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                replaced.append({"path": rel, "replaced_base": os.path.exists(dst)})
                shutil.copy2(src, dst)
    api = build_api_runtime(out, [r["path"] for r in replaced], cfg) if variant == "api_monitor" else None
    files = {}
    for dp, dn, fn in os.walk(out):
        for f in fn:
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, out)
            if rel == "COMPOSED.json":
                continue
            files[rel] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    info = {"variant": variant, "variant_files": replaced, "no_training": bool(cfg.get("no_training")),
            "second_set": bool(cfg.get("second_set")), "source_board": bool(cfg.get("source_board")),
            "api_runtime": api, "n_files": len(files), "sha256": files}
    with open(os.path.join(out, "COMPOSED.json"), "w") as f:
        json.dump(info, f, indent=1, sort_keys=True)
    return info


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    info = compose(load_config(a.config), a.out, a.force)
    print(json.dumps({k: v for k, v in info.items() if k not in ("sha256", "variant_files")}, indent=1))
    api = info.get("api_runtime")
    if api and api["config_pin_matches"] is False:
        print(f"monitor_client_sha256 in {a.config} differs from the composed client: set it to "
              f"{api['monitor_client_sha256']} (preflight refuses the run otherwise)", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
