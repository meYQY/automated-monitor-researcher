"""Secrets live as files in a config-given directory (0700) and are read only by the brain.

Never log a secret, never bind the secrets dir into any container, never pass a key into a container's environment.
`amr_hf_token` is optional (the AMR normally downloads anonymously); it is the ONLY HF token the download tool may use,
and never a personal gated token.
"""
from __future__ import annotations

import os

REQUIRED = ("anthropic_key", "deepseek_key")
OPTIONAL = ("amr_hf_token",)


def _read(path: str) -> str | None:
    try:
        with open(path) as f:
            v = f.read().strip()
        return v or None
    except OSError:
        return None


class Secrets:
    """Lazy reader. `get()` reads from disk each time (cheap; keeps nothing in long-lived attributes)."""

    def __init__(self, secrets_dir: str):
        self.dir = secrets_dir

    def get(self, name: str) -> str | None:
        return _read(os.path.join(self.dir, name))

    def require(self, name: str) -> str:
        v = self.get(name)
        if not v:
            raise RuntimeError(f"missing secret {name!r} in {self.dir} (expected a 0700 file)")
        return v

    def check(self) -> list[str]:
        """Names of required secrets that are missing (for a startup preflight)."""
        return [n for n in REQUIRED if not self.get(n)]
