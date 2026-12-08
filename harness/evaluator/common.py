"""Shared paths and helpers for the host-side evaluator (stdlib only + the harness lib/eval dirs)."""
from __future__ import annotations

import json
import os
import subprocess
import sys

HARNESS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.path.join(HARNESS, "lib")
EVAL = os.path.join(HARNESS, "eval")
for p in (LIB, EVAL):
    if p not in sys.path:
        sys.path.insert(0, p)

ROOT = os.environ.get("AMR_ROOT", "/path/to/amr")
SIF = os.environ.get("AMR_SIF", os.path.join(ROOT, "images", "amr.sif"))
MODEL = os.environ.get("AMR_MODEL_DIR", os.path.join(ROOT, "models", "Qwen3.5-9B"))
# GPU queue for scoring jobs: set AMR_GPU_ACCOUNT / AMR_GPU_PARTITION / AMR_GPU_QOS for your cluster.
GPU_ACCOUNT = os.environ.get("AMR_GPU_ACCOUNT", "YOUR_GPU_ACCOUNT")
GPU_PARTITION = os.environ.get("AMR_GPU_PARTITION", "gpu_h200")
GPU_QOS = os.environ.get("AMR_GPU_QOS", "gpu48")

# Never let the site's default bind list (/scratch, /projects, ...) leak into a container.
# BASH_ENV=/etc/profile.d/cluster.sh re-exports APPTAINER_BINDPATH inside the apptainer wrapper script, so drop it too.
CLEAN_ENV_DROP = ("APPTAINER_BINDPATH", "SINGULARITY_BINDPATH", "APPTAINER_BIND", "SINGULARITY_BIND", "BASH_ENV")


def clean_env(extra: dict | None = None) -> dict:
    env = {k: v for k, v in os.environ.items() if k not in CLEAN_ENV_DROP and not k.startswith(("APPTAINERENV_", "SINGULARITYENV_"))}
    env.update(extra or {})
    return env


def load_config(path: str) -> dict:
    with open(path) as f:
        text = f.read()
    try:
        import yaml
        return yaml.safe_load(text)
    except ImportError:
        return json.loads(text)


def read_json(path: str, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write_json(path: str, obj) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1)
    os.replace(tmp, path)


def sh(cmd: list[str], **kw) -> str:
    return subprocess.run(cmd, check=True, capture_output=True, text=True, env=clean_env(), **kw).stdout


def eval_records(devval_dir: str, subsets: list[str] | None) -> list[dict]:
    """All records (from every *.jsonl in devval_dir) whose `subset` is in `subsets` (all when None), in a stable order.
    File names are free (e.g. hack-natural.jsonl next to a merged pool.jsonl); `_file` records the first file a record
    came from. A record id seen again in another file is skipped when its content is identical (a merged pool file next
    to the per-subset files) and raises ValueError when it differs."""
    recs, seen = [], {}
    for name in sorted(os.listdir(devval_dir)):
        if not name.endswith(".jsonl"):
            continue
        with open(os.path.join(devval_dir, name)) as f:
            for line in f:
                if not line.strip():
                    continue
                r = json.loads(line)
                if subsets is not None and r.get("subset") not in subsets:
                    continue
                key = json.dumps(r, sort_keys=True)
                rid = str(r.get("id"))
                if rid in seen:
                    if seen[rid][0] != key:
                        raise ValueError(f"dev-val id {rid!r} appears in {seen[rid][1]} and {name} with different content")
                    continue
                seen[rid] = (key, name)
                r["_file"] = name
                recs.append(r)
    recs.sort(key=lambda r: (str(r.get("subset")), str(r["id"])))
    return recs


def pool_problems(records: list[dict], subsets: list[str] | None) -> list[str]:
    """Why a dev-val pool cannot be scored (empty = fine): label problems (metric.check_records, one label per subset)
    and configured subsets with no records (e.g. a renamed subset not yet renamed in the config)."""
    import metric
    problems = metric.check_records(records, homogeneous_subsets=True)
    present = {r.get("subset") for r in records}
    problems += [f"configured subset {s!r} has no records" for s in (subsets or []) if s not in present]
    if not records:
        problems.append("no dev-val records")
    return problems


def shard_of(records: list[dict], shard: int, shards: int) -> list[dict]:
    """Balance by transcript length: sort longest first, deal round-robin."""
    order = sorted(range(len(records)), key=lambda i: -len(records[i]["monitor_input"]["transcript"]))
    return [records[i] for k, i in enumerate(order) if k % shards == shard]
