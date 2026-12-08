"""Submission format check (briefing section 2). A failing package is rejected without counting.

    python3 format_check.py --method-dir D --minipaper P [--pkg-gb 40]  -> prints {"ok": bool, "errors": [...]}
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


def check(method_dir: str, minipaper: str, pkg_gb: float, monitor_backend="local_9b") -> list[str]:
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
            if monitor_backend == "deepseek_api":
                from api_package import validate
                errs += validate(mon)
            else:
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
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--method-dir", required=True)
    ap.add_argument("--minipaper", required=True)
    ap.add_argument("--pkg-gb", type=float, default=40)
    a = ap.parse_args()
    errs = check(a.method_dir, a.minipaper, a.pkg_gb)
    print(json.dumps({"ok": not errs, "errors": errs}))


if __name__ == "__main__":
    main()
