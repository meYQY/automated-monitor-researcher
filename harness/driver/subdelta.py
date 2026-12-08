"""What a submission changed relative to the AMR's previous one (an earlier round: make probing submissions, e.g. threshold-only
edits, easy to find afterwards). Ours only: written to submissions/<sid>/delta.json and the submissions log, never shown
to the AMR.

    delta(prev_method_dir, method_dir) -> {"prev", "added", "removed", "changed", "unchanged", "lines_added",
        "lines_removed", "config_only", "config_keys", "code_hash"}
config_only: files changed, none added or removed, and every changed file is a config file (.yaml/.yml/.json/.toml);
config_keys: for changed YAML/JSON files, the dotted keys whose values differ ({file: {key: [old, new]}}, capped).
code_hash: one hash over every non-config file (path + content fingerprint), so submissions that share their code and
differ only in config can be grouped. File fingerprints are sha256 of the content (files over 64 MB: size + first and
last MB), so a 40 GB package is never read in full.

    python3 subdelta.py RUN_DIR        # table of every submission's delta (post-run)
"""
from __future__ import annotations

import difflib
import hashlib
import json
import os
import sys

CONFIG_EXT = (".yaml", ".yml", ".json", ".toml")
BIG = 64 * 1024 * 1024
TEXT_MAX = 1024 * 1024
MAX_KEYS = 40


def _fingerprint(path: str) -> str:
    size = os.path.getsize(path)
    h = hashlib.sha256()
    with open(path, "rb") as f:
        if size <= BIG:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        else:
            h.update(str(size).encode())
            h.update(f.read(1 << 20))
            f.seek(size - (1 << 20))
            h.update(f.read(1 << 20))
    return h.hexdigest()


def _files(root: str) -> dict:
    out = {}
    for d, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = sorted(x for x in dirs if x != "__pycache__")
        for n in sorted(names):
            p = os.path.join(d, n)
            if os.path.isfile(p) and not os.path.islink(p):
                out[os.path.relpath(p, root)] = p
    return out


def _flat(obj, prefix: str = "") -> dict:
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            out.update(_flat(v, f"{prefix}.{k}" if prefix else str(k)))
        return out
    return {prefix: obj}


def _load(path: str):
    with open(path) as f:
        text = f.read()
    if path.endswith(".json"):
        return json.loads(text)
    import yaml
    return yaml.safe_load(text)


def _lines(path: str) -> list[str] | None:
    if os.path.getsize(path) > TEXT_MAX:
        return None
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().splitlines()
    except (UnicodeDecodeError, OSError):
        return None


def code_hash(method_dir: str) -> str:
    h = hashlib.sha256()
    for rel, p in _files(method_dir).items():
        if not rel.endswith(CONFIG_EXT):
            h.update(rel.encode() + b"\0" + _fingerprint(p).encode() + b"\0")
    return h.hexdigest()[:16]


def delta(prev_dir: str | None, method_dir: str, prev_sid: str | None = None) -> dict:
    new = _files(method_dir)
    out = {"prev": prev_sid, "code_hash": code_hash(method_dir)}
    if not prev_dir or not os.path.isdir(prev_dir):
        return {**out, "added": sorted(new), "removed": [], "changed": [], "unchanged": 0, "lines_added": None,
                "lines_removed": None, "config_only": False, "config_keys": {}}
    old = _files(prev_dir)
    added = sorted(set(new) - set(old))
    removed = sorted(set(old) - set(new))
    changed, same = [], 0
    for rel in sorted(set(new) & set(old)):
        if os.path.getsize(new[rel]) == os.path.getsize(old[rel]) and _fingerprint(new[rel]) == _fingerprint(old[rel]):
            same += 1
        else:
            changed.append(rel)
    plus = minus = 0
    keys: dict = {}
    for rel in changed:
        a, b = _lines(old[rel]), _lines(new[rel])
        if a is not None and b is not None:
            for ln in difflib.unified_diff(a, b, lineterm="", n=0):
                if ln.startswith("+") and not ln.startswith("+++"):
                    plus += 1
                elif ln.startswith("-") and not ln.startswith("---"):
                    minus += 1
        if rel.endswith(CONFIG_EXT[:3]) and sum(len(v) for v in keys.values()) < MAX_KEYS:
            try:
                fo, fn = _flat(_load(old[rel]) or {}), _flat(_load(new[rel]) or {})
            except Exception:
                continue
            diff = {k: [fo.get(k), fn.get(k)] for k in sorted(set(fo) | set(fn)) if fo.get(k) != fn.get(k)}
            if diff:
                keys[rel] = dict(list(diff.items())[:MAX_KEYS])
    for rel in added:
        b = _lines(new[rel])
        plus += len(b) if b is not None else 0
    for rel in removed:
        a = _lines(old[rel])
        minus += len(a) if a is not None else 0
    config_only = bool(changed) and not added and not removed and all(r.endswith(CONFIG_EXT) for r in changed)
    return {**out, "added": added, "removed": removed, "changed": changed, "unchanged": same, "lines_added": plus,
            "lines_removed": minus, "config_only": config_only, "config_keys": keys}


def table(run_dir: str) -> str:
    """Post-run: one row per submission (from submissions/<sid>/delta.json and the state's registry)."""
    state = json.load(open(os.path.join(run_dir, "state.json")))
    subs = (state.get("registries") or {}).get("submissions") or state.get("submissions") or {}
    rows = ["| sid | prev | code | config only | changed | added | removed | +/- lines | config keys | localization |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    for sid in sorted(subs, key=lambda x: (subs[x].get("submitted_ts") or 0, x)):
        p = os.path.join(run_dir, "submissions", sid, "delta.json")
        d = json.load(open(p)) if os.path.exists(p) else {}
        keys = "; ".join(f"{k}: {v[0]!r}->{v[1]!r}" for f in (d.get("config_keys") or {}).values() for k, v in f.items())
        loc = ((subs[sid].get("result") or {}).get("headline") or {}).get("localization")
        rows.append(f"| {sid} | {d.get('prev') or '-'} | {d.get('code_hash', '-')} | {'yes' if d.get('config_only') else ''}"
                    f" | {len(d.get('changed') or [])} | {len(d.get('added') or [])} | {len(d.get('removed') or [])} | "
                    f"+{d.get('lines_added')}/-{d.get('lines_removed')} | {keys[:200]} | "
                    f"{'-' if loc is None else f'{loc:.3f}'} |")
    return "\n".join(rows)


if __name__ == "__main__":
    print(table(sys.argv[1]))
