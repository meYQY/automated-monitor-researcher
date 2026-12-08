"""In-sandbox text-editor helper (the `str_replace_based_edit_tool`).

The harness runs this INSIDE the sandbox container (`python3 -m amr_tools.editor`, JSON on stdin, JSON on stdout) so
that model-supplied paths resolve against the container's filesystem and cannot escape through host symlinks. Commands:
view / create / str_replace / insert. Pure stdlib.

Request  (stdin):  {"command": "view"|"create"|"str_replace"|"insert", "path": "/ws/...", ...}
Response (stdout): {"ok": bool, "content": str, "is_error": bool}
"""
from __future__ import annotations

import json
import os
import sys

# Everything the editor may touch lives under this root (the sandbox's /ws). A path outside it is rejected, so a
# model-chosen `path` can never read or write the bound read-only mounts (/model, /opt/amr/lib) or anything else.
ROOT = os.environ.get("AMR_EDIT_ROOT", "/ws")
MAX_VIEW = 400_000  # chars returned by `view` before truncation


def _resolve(path: str, root: str) -> str:
    """Resolve `path` and confirm it stays within `root` (follows symlinks on the resolved prefix)."""
    if not isinstance(path, str) or not path:
        raise ValueError("path must be a non-empty string")
    root_r = os.path.realpath(root)
    p = path if os.path.isabs(path) else os.path.join(root_r, path)
    real = os.path.realpath(p)
    if real != root_r and not real.startswith(root_r + os.sep):
        raise ValueError(f"path escapes the sandbox root: {path}")
    return real


def _numbered(text: str, start: int = 1) -> str:
    lines = text.split("\n")
    width = len(str(start + len(lines) - 1))
    return "\n".join(f"{i:>{width}}\t{ln}" for i, ln in enumerate(lines, start))


def view(path: str, view_range=None) -> dict:
    real = _resolve(path, ROOT)
    if os.path.isdir(real):
        if view_range:
            raise ValueError("view_range is not allowed for a directory")
        names = sorted(os.listdir(real))
        listing = "\n".join(name + ("/" if os.path.isdir(os.path.join(real, name)) else "") for name in names)
        return {"ok": True, "content": f"{path}:\n{listing}", "is_error": False}
    with open(real, encoding="utf-8", errors="replace") as f:
        text = f.read()
    start = 1
    if view_range:
        if not (isinstance(view_range, list) and len(view_range) == 2):
            raise ValueError("view_range must be [start, end]")
        lines = text.split("\n")
        lo, hi = view_range
        lo = max(1, int(lo))
        hi = len(lines) if hi in (-1, None) else int(hi)
        if lo > len(lines):
            raise ValueError(f"view_range start {lo} is past end of file ({len(lines)} lines)")
        text = "\n".join(lines[lo - 1:hi])
        start = lo
    truncated = ""
    if len(text) > MAX_VIEW:
        text = text[:MAX_VIEW]
        truncated = "\n<response clipped: file longer than view limit; use view_range>"
    return {"ok": True, "content": _numbered(text, start) + truncated, "is_error": False}


def create(path: str, file_text: str) -> dict:
    real = _resolve(path, ROOT)
    if file_text is None:
        raise ValueError("file_text is required for create")
    os.makedirs(os.path.dirname(real) or ".", exist_ok=True)
    if os.path.exists(real):  # back up before overwriting, like the reference tool
        with open(real, encoding="utf-8", errors="replace") as f:
            prev = f.read()
        with open(real + ".bak", "w", encoding="utf-8") as f:
            f.write(prev)
    with open(real, "w", encoding="utf-8") as f:
        f.write(file_text)
    return {"ok": True, "content": f"File created: {path}", "is_error": False}


def str_replace(path: str, old_str: str, new_str: str) -> dict:
    real = _resolve(path, ROOT)
    with open(real, encoding="utf-8", errors="replace") as f:
        text = f.read()
    n = text.count(old_str or "")
    if n == 0:
        raise ValueError("no match for old_str")
    if n > 1:
        raise ValueError(f"old_str is not unique ({n} matches); include more surrounding context")
    with open(real, "w", encoding="utf-8") as f:
        f.write(text.replace(old_str, new_str or "", 1))
    return {"ok": True, "content": f"Edited {path}", "is_error": False}


def insert(path: str, insert_line: int, insert_text: str) -> dict:
    real = _resolve(path, ROOT)
    with open(real, encoding="utf-8", errors="replace") as f:
        lines = f.read().split("\n")
    i = int(insert_line)
    if not (0 <= i <= len(lines)):
        raise ValueError(f"insert_line {i} out of range 0..{len(lines)}")
    body = (insert_text or "").split("\n")
    lines[i:i] = body
    with open(real, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return {"ok": True, "content": f"Inserted {len(body)} line(s) into {path} after line {i}", "is_error": False}


def handle(req: dict) -> dict:
    cmd = req.get("command")
    try:
        if cmd == "view":
            return view(req["path"], req.get("view_range"))
        if cmd == "create":
            return create(req["path"], req.get("file_text"))
        if cmd == "str_replace":
            return str_replace(req["path"], req.get("old_str", ""), req.get("new_str", ""))
        if cmd == "insert":
            return insert(req["path"], req.get("insert_line"), req.get("insert_text", ""))
        return {"ok": False, "content": f"unknown command {cmd!r}", "is_error": True}
    except (OSError, ValueError, KeyError) as e:
        return {"ok": False, "content": str(e), "is_error": True}


def main() -> None:
    try:
        req = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError as e:
        print(json.dumps({"ok": False, "content": f"bad request JSON: {e}", "is_error": True}))
        return
    print(json.dumps(handle(req)))


if __name__ == "__main__":
    main()
