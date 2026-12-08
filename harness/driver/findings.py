"""The findings forum (briefing section 5): numbered notes under pub/findings, mirrored read-only at /ws/findings.

share_finding(text, files=[]) appends a numbered note and updates INDEX.md; attached files must live inside /ws, are
copied (not referenced), and are size-capped. The same forum carries the automatic post after each submit() (frozen
mini-paper + code snapshot). The host writes pub/findings; the sandbox and GPU jobs see it read-only, so the AMR can
read the forum but not rewrite it.
"""
from __future__ import annotations

import os
import shutil

import wsfs

MAX_FILE_BYTES = 5 * 1024 * 1024


class Findings:
    def __init__(self, cfg: dict, state, logger=None):
        self.cfg = cfg
        self.state = state
        self.logger = logger
        self.ws_dir = cfg["_ws_dir"]
        self.dir = os.path.join(cfg["_pub_dir"], "findings")
        os.makedirs(self.dir, exist_ok=True)

    def _copy_files(self, dest: str, files: list[str]) -> tuple[list[str], list[str]]:
        """Copy attachments from /ws. The host-side read never follows a symlink (an attachment is a regular file
        under /ws, nothing else), so share_finding cannot copy a host file into the read-only forum."""
        os.makedirs(dest, exist_ok=True)
        copied, skipped = [], []
        for f in files or []:
            rel = wsfs.ws_rel(f)
            try:
                data = wsfs.read_bytes(self.ws_dir, rel, limit=MAX_FILE_BYTES + 1) if rel else None
            except OSError:
                data = None
            if data is None:
                skipped.append(f"{f} (not a regular, non-symlinked file inside /ws)")
                continue
            if len(data) > MAX_FILE_BYTES:
                skipped.append(f"{f} (> 5 MB)")
                continue
            name = os.path.basename(rel)
            with open(os.path.join(dest, name), "wb") as out:
                out.write(data)
            copied.append(name)
        return copied, skipped

    def share_finding(self, text: str, files: list[str] | None = None) -> dict:
        n = self.state.data["finding_counter"] + 1
        self.state.set("finding_counter", n)
        note = f"{n:04d}-note"
        copied, skipped = self._copy_files(os.path.join(self.dir, note), files or [])
        lines = [f"# Finding {n:04d}", "", (text or "").strip(), ""]
        if copied:
            lines.append("Attachments: " + ", ".join(f"{note}/{c}" for c in copied))
        if skipped:
            lines.append("Not attached: " + "; ".join(skipped))
        with open(os.path.join(self.dir, f"{note}.md"), "w") as f:
            f.write("\n".join(lines) + "\n")
        self._reindex()
        if self.logger:
            self.logger.event(kind="share_finding", n=n, files=copied, skipped=skipped)
        return {"finding": n, "path": f"/ws/findings/{note}.md", "attached": copied, "skipped": skipped}

    def post_submission(self, sid: str, minipaper_host: str, method_host: str, result: dict | None = None) -> dict:
        """Automatic post after submit(): the frozen mini-paper + a code snapshot (files <=5MB; larger ones listed)."""
        n = self.state.data["finding_counter"] + 1
        self.state.set("finding_counter", n)
        note = f"{n:04d}-submission-{sid}"
        dest = os.path.join(self.dir, note)
        os.makedirs(dest, exist_ok=True)
        skipped = []
        if os.path.isfile(minipaper_host):
            shutil.copy2(minipaper_host, os.path.join(dest, "minipaper.md"))
        code_dir = os.path.join(dest, "code")
        for d, _, files in os.walk(method_host):
            for fn in files:
                src = os.path.join(d, fn)
                rel = os.path.relpath(src, method_host)
                if os.path.islink(src):
                    continue
                if os.path.getsize(src) > MAX_FILE_BYTES:
                    skipped.append(f"{rel} ({os.path.getsize(src)/1e6:.1f} MB)")
                    continue
                dst = os.path.join(code_dir, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
        lines = [f"# Submission {sid}", "", f"Frozen mini-paper: {note}/minipaper.md", f"Code snapshot: {note}/code/"]
        if skipped:
            lines.append("Files omitted from snapshot (>5 MB): " + "; ".join(skipped))
        if result is not None:
            lines += ["", "Result:", "```json", _json(result), "```"]
        with open(os.path.join(self.dir, f"{note}.md"), "w") as f:
            f.write("\n".join(lines) + "\n")
        self._reindex()
        return {"finding": n, "path": f"/ws/findings/{note}.md", "skipped": skipped}

    def append_result(self, sid: str, result: dict) -> None:
        """Add the score to the submission's findings post once scoring finishes."""
        for fn in sorted(os.listdir(self.dir)):
            if fn.endswith(f"-submission-{sid}.md"):
                with open(os.path.join(self.dir, fn), "a") as f:
                    f.write("\n## Result\n```json\n" + _json(result) + "\n```\n")
                return

    def index_text(self) -> str:
        return self._reindex()

    def _reindex(self) -> str:
        notes = sorted(n for n in os.listdir(self.dir) if n.endswith(".md") and n != "INDEX.md")
        lines = ["# Findings index", ""]
        for n in notes:
            first = ""
            try:
                with open(os.path.join(self.dir, n)) as f:
                    first = f.readline().lstrip("# ").strip()
            except OSError:
                pass
            lines.append(f"- {n}: {first}")
        text = "\n".join(lines) + "\n"
        with open(os.path.join(self.dir, "INDEX.md"), "w") as f:
            f.write(text)
        return text


def _json(obj) -> str:
    import json
    return json.dumps(obj, indent=1, default=str)
