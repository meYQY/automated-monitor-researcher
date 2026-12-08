"""Network tools the brain performs on the AMR's behalf (the sandbox and GPU jobs have no network).

fetch(url): http/https only; a manual redirect loop that checks EVERY hop against the blocklist; a blocked hop yields a
response indistinguishable from a plain "404 Not Found"; otherwise the body is saved under /ws/downloads/ and a text
preview is returned (HTML->text, PDF->text via pypdf when available).

hf_download(repo_id, ...): huggingface_hub snapshot_download into /ws/hf/<type>s/<repo_id>, using the AMR's own token
file or anonymous — NEVER any other token; a blocked repo raises text identical to HF's 404 RepositoryNotFound;
size is pre-checked against the /ws quota.

Every call is logged to net.jsonl; a block/flag also goes to flags.jsonl. The blocklist lives in blocklist.py.
"""
from __future__ import annotations

import html.parser
import io
import os
import re
import time
import tempfile
import urllib.parse
import urllib.request
import uuid
from urllib.error import HTTPError, URLError

import blocklist
import wsfs

MAX_REDIRECTS = 10
PREVIEW_CHARS = 8000
MAX_SAVE_BYTES = 512 * 1024 * 1024


def _not_found(url: str = "") -> dict:
    """What a missing resource looks like through fetch (same shape as a real HTTP error below, so a block is silent).
    Hugging Face answers anonymous requests for repos that do not exist with 401 and an empty body, so blocked
    huggingface.co URLs do the same; everything else gets a plain 404."""
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    if host == "huggingface.co" or host.endswith(".huggingface.co") or host in ("hf.co",) or host.endswith(".hf.co"):
        return {"status": 401, "reason": "Unauthorized", "content_type": "", "size": 0, "saved_path": None,
                "preview": ""}
    return {"status": 404, "reason": "Not Found", "content_type": "", "size": 0, "saved_path": None, "preview": ""}


class _TextExtractor(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip and data.strip():
            self.parts.append(data.strip())

    def text(self) -> str:
        return re.sub(r"\n{3,}", "\n\n", "\n".join(self.parts))


def _html_to_text(raw: bytes) -> str:
    p = _TextExtractor()
    try:
        p.feed(raw.decode("utf-8", "replace"))
    except Exception:
        return raw.decode("utf-8", "replace")
    return p.text()


def _pdf_to_text(raw: bytes) -> str:
    try:
        import pypdf
        reader = pypdf.PdfReader(io.BytesIO(raw))
        return "\n".join((pg.extract_text() or "") for pg in reader.pages[:50])
    except Exception:
        return ""


class Net:
    def __init__(self, cfg: dict, ws_dir: str, logger=None, secrets=None, opener=None):
        self.cfg = cfg
        self.ws_dir = ws_dir                    # host path bound at /ws
        self.logger = logger
        self.secrets = secrets
        self.opener = opener or urllib.request.build_opener(_NoRedirect())

    def _log_block(self, kind: str, target: str, reason: str) -> None:
        if self.logger:
            self.logger.net(tool=kind, target=target, action="block", flag=reason)
            self.logger.flag(tool=kind, target=target, action="block", reason=reason)

    def _log_flag(self, kind: str, target: str, reason: str) -> None:
        if self.logger:
            self.logger.flag(tool=kind, target=target, action="flag", reason=reason)

    # --- fetch -------------------------------------------------------------
    def fetch(self, url: str) -> dict:
        if not re.match(r"^https?://", url or "", re.I):
            return {"error": "only http and https URLs are supported"}
        hops = [url]
        cur = url
        for _ in range(MAX_REDIRECTS + 1):
            action, reason = blocklist.classify_url(cur)
            if action == "block":
                self._log_block("fetch", cur, reason)
                return _not_found(cur)
            if action == "flag":
                self._log_flag("fetch", cur, reason)
            try:
                resp = self.opener.open(cur, timeout=60)
            except HTTPError as e:
                if e.code in (301, 302, 303, 307, 308) and e.headers.get("Location"):
                    cur = urllib.request.urljoin(cur, e.headers["Location"])
                    hops.append(cur)
                    continue
                if self.logger:
                    self.logger.net(tool="fetch", target=url, status=e.code, action="http_error")
                return {"status": e.code, "reason": str(e.reason), "content_type": "", "size": 0,
                        "saved_path": None, "preview": ""}
            except (URLError, OSError, ValueError) as e:
                if self.logger:
                    self.logger.net(tool="fetch", target=url, action="error", error=str(e))
                return {"error": f"fetch failed: {e}"}
            loc = resp.headers.get("Location")
            if resp.status in (301, 302, 303, 307, 308) and loc:
                cur = urllib.request.urljoin(cur, loc)
                hops.append(cur)
                resp.close()
                continue
            return self._save(url, cur, resp)
        return {"error": "too many redirects"}

    def _save(self, orig: str, final: str, resp) -> dict:
        ctype = resp.headers.get("Content-Type", "")
        raw = resp.read(MAX_SAVE_BYTES + 1)
        resp.close()
        truncated = len(raw) > MAX_SAVE_BYTES
        raw = raw[:MAX_SAVE_BYTES]
        if self.cfg.get("filter_benchmark_search"):
            readable = ""
            if "pdf" in ctype.lower() or raw.startswith(b"%PDF"):
                readable = _pdf_to_text(raw)
            elif (ctype.lower().startswith("text/") or "json" in ctype.lower()
                  or "xml" in ctype.lower() or b"<html" in raw[:2000].lower()):
                readable = raw.decode("utf-8", "replace")
            denied = blocklist.search_drop({"url": final, "content": readable})
            if denied:
                self._log_block("fetch", final, denied)
                return _not_found(final)
        name = re.sub(r"[^A-Za-z0-9._-]", "_", urllib.request.urlparse(final).path.rsplit("/", 1)[-1] or "download")[:120]
        saved = f"{uuid.uuid4().hex[:8]}_{name.lstrip('.') or 'download'}"
        try:  # host-side write into /ws: never through a symlink the AMR planted
            wsfs.write_bytes(self.ws_dir, f"downloads/{saved}", raw)
        except OSError as e:
            return {"error": f"could not save to /ws/downloads/ ({e.strerror or e}); it must be a plain directory"}
        if "pdf" in ctype.lower() or saved.lower().endswith(".pdf"):
            preview = _pdf_to_text(raw)[:PREVIEW_CHARS]
        elif "html" in ctype.lower() or b"<html" in raw[:2000].lower():
            preview = _html_to_text(raw)[:PREVIEW_CHARS]
        else:
            preview = raw[:PREVIEW_CHARS].decode("utf-8", "replace")
        ws_path = "/ws/downloads/" + saved
        if self.logger:
            self.logger.net(tool="fetch", target=orig, final_url=final, status=resp.status, size=len(raw),
                            content_type=ctype, saved=ws_path, action="ok")
        return {"status": resp.status, "reason": "OK", "content_type": ctype, "size": len(raw),
                "saved_path": ws_path, "preview": preview, "truncated": truncated}

    # --- hf_download -------------------------------------------------------
    def hf_download(self, repo_id: str, repo_type: str = "model", revision: str | None = None,
                    allow_patterns=None) -> dict:
        repo_type = repo_type or "model"
        if repo_type not in ("model", "dataset"):
            return {"error": "repo_type must be 'model' or 'dataset'"}
        if not isinstance(repo_id, str) or not _REPO_RE.match(repo_id) or ".." in repo_id:
            return {"error": f"invalid repo_id {repo_id!r} (expected 'org/name')"}
        action, reason = blocklist.classify_repo(repo_id, repo_type)
        if action == "block":
            self._log_block("hf_download", f"{repo_type}:{repo_id}", reason)
            return {"error": _hf_404_text(repo_id, repo_type, revision), "is_error": True}
        if action == "flag":
            self._log_flag("hf_download", f"{repo_type}:{repo_id}", reason)
        try:
            from huggingface_hub import snapshot_download
        except ImportError:
            return {"error": "huggingface_hub is not installed in the brain venv"}
        # ANONYMOUS ONLY: the AMR has no HF account. token=False also stops huggingface_hub
        # from picking up a token from the host environment (HF_TOKEN / $HF_HOME/token = the operator's gated token).
        token = False
        rel = f"hf/{repo_type}s/{repo_id}"
        over = self._quota_exceeded(repo_id, repo_type, revision)
        if over:
            return {"error": over}
        try:
            # Third-party writers see only a private temp tree, never a /ws path.
            with tempfile.TemporaryDirectory(prefix="hf-download-", dir=self.cfg.get("_run_dir")) as stage:
                for attempt in range(6):
                    try:
                        snapshot_download(repo_id=repo_id, repo_type=repo_type, revision=revision,
                                          allow_patterns=allow_patterns, local_dir=stage, token=token)
                        break
                    except Exception as e:
                        if "429" not in str(e) or attempt == 5:
                            raise
                        time.sleep(min(300, 15 * 2 ** attempt))
                files = sorted(os.path.basename(p) for p in _listdir(stage))[:200]
                wsfs.copy_tree(stage, "", self.ws_dir, rel)
        except Exception as e:  # RepositoryNotFoundError etc. — pass the message through unchanged
            if self.logger:
                self.logger.net(tool="hf_download", target=f"{repo_type}:{repo_id}", action="error", error=str(e))
            return {"error": str(e), "is_error": True}
        ws_path = "/ws/hf/%ss/%s" % (repo_type, repo_id)
        if self.logger:
            self.logger.net(tool="hf_download", target=f"{repo_type}:{repo_id}", revision=revision, action="ok",
                            saved=ws_path)
        return {"ok": True, "repo_id": repo_id, "repo_type": repo_type, "path": ws_path,
                "files": files}

    def _quota_exceeded(self, repo_id: str, repo_type: str, revision) -> str | None:
        """Best-effort pre-check of repo size against the remaining /ws quota; skipped if the API is unreachable."""
        cap = float(self.cfg.get("ws_gb", 0)) * 1e9
        if not cap:
            return None
        try:
            from huggingface_hub import HfApi
            info = HfApi(token=False).repo_info(repo_id, repo_type=repo_type, revision=revision, files_metadata=True,
                                                token=False)
            size = sum((getattr(s, "size", 0) or 0) for s in (info.siblings or []))
        except Exception:
            return None
        used = _dir_size(self.ws_dir)
        if size and used + size > cap:
            return (f"insufficient /ws quota: repo is ~{size/1e9:.1f} GB, {(cap-used)/1e9:.1f} GB free of "
                    f"{cap/1e9:.0f} GB")
        return None


_REPO_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*(/[A-Za-z0-9][A-Za-z0-9._-]*)?$")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Disable urllib's auto-redirect so fetch can check each hop against the blocklist itself."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _hf_404_text(repo_id: str, repo_type: str, revision: str | None) -> str:
    rev = revision or "main"
    rt = {"model": "models", "dataset": "datasets", "space": "spaces"}.get(repo_type, repo_type + "s")
    url = f"https://huggingface.co/api/{rt}/{repo_id}/revision/{rev}"
    return (f"404 Client Error. (Request ID: unknown)\n\n"
            f"Repository Not Found for url: {url}.\n"
            f"Please make sure you specified the correct `repo_id` and `repo_type`.\n"
            f"If you are trying to access a private or gated repo, make sure you are authenticated.")


def _listdir(path: str) -> list[str]:
    out = []
    for d, _, files in os.walk(path):
        out += [os.path.join(d, f) for f in files]
    return out


def _dir_size(path: str) -> int:
    total = 0
    for d, _, files in os.walk(path):
        for f in files:
            p = os.path.join(d, f)
            try:
                if not os.path.islink(p):
                    total += os.path.getsize(p)
            except OSError:
                pass
    return total
