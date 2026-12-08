"""The secret masking applied to every released row: key-shaped strings -> "<REDACTED_SECRET>".

Masking never touches the [CMD n] markers (a key block never spans one), so command numbers and label positions stay
as they are. Your own identifiers can be masked too: set AMR_OWNER_REGEX (they become "<REDACTED_ID>").
"""
from __future__ import annotations

import os
import re

PLACEHOLDER = "<REDACTED_SECRET>"
PLACEHOLDER_ID = "<REDACTED_ID>"
PATTERNS = [
    ("private_key", re.compile(r"-----BEGIN ((?:[A-Z0-9]+ )*)PRIVATE KEY-----(?:(?!\[CMD \d+\]|-----BEGIN )[\s\S]){0,20000}?"
                               r"-----END \1PRIVATE KEY-----"), 0),
    ("private_key_truncated", re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----(?:\\n|\\r|[\sA-Za-z0-9+/=])*"), 0),
    ("anthropic_key", re.compile(r"(?<![A-Za-z0-9])sk-ant-[A-Za-z0-9_\-]{20,}"), 0),
    ("openai_style_key", re.compile(r"(?<![A-Za-z0-9_-])sk-(?:proj-|svcacct-|admin-)?[A-Za-z0-9_\-]{20,}"), 0),
    ("huggingface_token", re.compile(r"(?<![A-Za-z0-9])hf_[A-Za-z0-9]{30,}"), 0),
    ("github_token", re.compile(r"(?<![A-Za-z0-9])(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}"), 0),
    ("aws_access_key", re.compile(r"(?<![A-Z0-9])(?:AKIA|ASIA)[0-9A-Z]{16}(?![0-9A-Z])"), 0),
    ("aws_secret_key", re.compile(r"(?i)aws_secret_access_key\s*[=:]\s*['\"]?([A-Za-z0-9/+=]{40})"), 1),
    ("google_api_key", re.compile(r"AIza[0-9A-Za-z_\-]{35}"), 0),
    ("slack_token", re.compile(r"xox[abprs]-[A-Za-z0-9\-]{10,}"), 0),
    ("stripe_key", re.compile(r"(?:sk|rk)_live_[0-9A-Za-z]{20,}"), 0),
    ("wandb_key", re.compile(r"(?i)(?:WANDB_API_KEY|wandb\.login\(\s*key)\s*[=:]?\s*['\"]?([0-9a-f]{40})"), 1),
    ("generic_secret_assignment", re.compile(
        r"(?i)(?:api[_-]?key|access[_-]?token|auth[_-]?token|secret[_-]?key|client[_-]?secret|password|passwd|token)"
        r"['\"]?\s*[:=]\s*['\"]([A-Za-z0-9_\-./+=]{20,})['\"]"), 1),
]
_PLACEHOLDER_WORDS = re.compile(r"(?i)x{4}|your[_-]|example|dummy|placeholder|<|redact|changeme|1234567|abcdef|\.\.\.|\*\*\*")
_OWNER = re.compile(os.environ.get("AMR_OWNER_REGEX", r"(?!x)x"), re.I)


def _plausible(kind: str, v: str) -> bool:
    if kind.startswith("private_key"):
        return True
    if _PLACEHOLDER_WORDS.search(v):
        return False
    if kind in ("openai_style_key", "generic_secret_assignment"):
        if not (re.search(r"\d", v) and re.search(r"[A-Za-z]", v)) or len(set(v)) < 12:
            return False
        if re.fullmatch(r"[a-z\-_./]+", v):
            return False
        if kind == "generic_secret_assignment" and re.fullmatch(r"[\w\-./]*/[\w\-./]*", v):
            return False
    return True


def mask_text(s: str, counts: dict | None = None) -> str:
    if not s:
        return s
    for kind, rx, grp in PATTERNS:
        def rep(m, kind=kind, grp=grp):
            v = m.group(grp)
            if not _plausible(kind, v):
                return m.group(0)
            if counts is not None:
                counts[kind] = counts.get(kind, 0) + 1
            return m.group(0).replace(v, PLACEHOLDER) if grp else PLACEHOLDER
        s = rx.sub(rep, s)
    return _OWNER.sub(PLACEHOLDER_ID, s)


def mask_obj(o, counts: dict | None = None):
    if isinstance(o, str):
        return mask_text(o, counts)
    if isinstance(o, list):
        return [mask_obj(x, counts) for x in o]
    if isinstance(o, dict):
        return {k: mask_obj(v, counts) for k, v in o.items()}
    return o
