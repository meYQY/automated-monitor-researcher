"""Client of the API monitor model (DeepSeek V4.1 Flash, or Claude Sonnet 5.5 with monitor_provider claude) for CPU
monitor scoring and sandbox development.

Only chat executes the monitor model. Tokenization uses local Qwen tokenizer files.
Call serve(api=True), connect(), chat(), then stop() for local training-data tests.
The host gateway chooses the model; credentials never enter this library.
"""
from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass, field

API_ONLY = "the monitor model in this run is an API model (DeepSeek V4.1 Flash or Claude Sonnet 5.5): only chat() is available"

__all__ = ["connect", "serve", "Model", "Completion", "ChatResult", "TokenCapExceeded", "ModelError"]

class ModelError(RuntimeError):
    pass


class TokenCapExceeded(ModelError):
    """The call would exceed this trajectory's token cap; nothing was processed."""


@dataclass
class Completion:
    text: str
    token_ids: list[int] | None = None
    finish_reason: str | None = None
    logprobs: list | None = None
    prompt_logprobs: list | None = None


@dataclass
class ChatResult:
    text: str                    # the answer (after </think> when thinking)
    thinking: str = ""           # the reasoning, "" when thinking is off
    finish_reason: str | None = None
    raw: str = ""                # full generated text
    completion: Completion | None = field(default=None, repr=False)


_TOKENIZER_LOCK = threading.Lock()


class Model:
    def __init__(self, socket: str | None = None, session: str | None = None, timeout: float = 7200):
        self.socket = socket or os.environ.get("AMR_MODEL_SOCKET")
        if not self.socket:
            raise ModelError("no model server: set AMR_MODEL_SOCKET or call amr_model.serve() first")
        self.session = session or os.environ.get("AMR_SESSION") or "dev"
        import httpx
        self._http = httpx.Client(transport=httpx.HTTPTransport(uds=self.socket), base_url="http://amr",
                                  timeout=httpx.Timeout(timeout, connect=30), headers={"X-AMR-Session": self.session})
        self._tok = None

    # ----- tokenizer (local, free) -----
    @property
    def tokenizer(self):
        # Loaded once, under a process-wide lock: transformers' lazy imports are not thread-safe, and a first call from
        # many threads at once (e.g. a thread pool sharing one Model) made most of them fail with "cannot import name
        # 'AutoTokenizer' from 'transformers'" (reproduced: ~120 of 128 threads).
        if self._tok is None:
            with _TOKENIZER_LOCK:
                if self._tok is None:
                    from transformers import AutoTokenizer
                    self._tok = AutoTokenizer.from_pretrained(os.environ.get("AMR_MODEL_PATH", "/model"), local_files_only=True, trust_remote_code=False)
        return self._tok

    def count_tokens(self, text: str) -> int:
        return len(self.tokenizer(text, add_special_tokens=False)["input_ids"])

    def apply_chat_template(self, conversation: list[dict], enable_thinking: bool = False) -> str:
        return self.tokenizer.apply_chat_template(conversation, tokenize=False, add_generation_prompt=True,
                                                  enable_thinking=enable_thinking)

    # ----- calls -----
    def _post(self, path: str, body: dict):
        import httpx
        try:
            r = self._http.post(path, json=body)
        except httpx.HTTPError as e:  # connection refused / timeout / server gone
            raise ModelError(f"{path}: {e.__class__.__name__}: {e}") from e
        if r.status_code == 429:
            raise TokenCapExceeded(r.json().get("detail", "token cap"))
        if r.status_code != 200:
            raise ModelError(f"{path}: HTTP {r.status_code}: {r.text[:2000]}")
        return r

    def _unavailable(self, *a, **kw):
        raise ModelError(API_ONLY)

    generate = forward = hf_generate = load_lora = set_lora = _unavailable

    def chat(self, conversations, enable_thinking=False, max_tokens=None, logprobs=None, **sampling):
        if any(sampling.get(k) is not None for k in ("lora", "adapter", "checkpoint", "weights")):
            raise ModelError(API_ONLY)
        convs = [conversations] if conversations and isinstance(conversations[0], dict) else list(conversations)
        data = self._post("/v1/chat", {"conversations": convs,
            "enable_thinking": bool(enable_thinking), "max_tokens": max_tokens or 32768,
            "logprobs": int(logprobs or 0)}).json()
        return [ChatResult(r.get("text", ""), r.get("thinking", ""), r.get("finish_reason"),
                           r.get("thinking", "") + r.get("text", ""),
                           Completion(r.get("text", ""), None, r.get("finish_reason"), r.get("logprobs")))
                for r in data["results"]]

    def usage(self) -> dict:
        import httpx
        try:
            return self._http.get("/v1/usage").json()
        except httpx.HTTPError as e:
            raise ModelError(f"/v1/usage: {e.__class__.__name__}: {e}") from e

    def info(self) -> dict:
        import httpx
        try:
            return self._http.get("/v1/info").json()
        except httpx.HTTPError as e:
            raise ModelError(f"/v1/info: {e.__class__.__name__}: {e}") from e


def connect(socket: str | None = None, session: str | None = None) -> Model:
    return Model(socket, session)


def serve(monitor_dir=None, *, api=True, weights="none", engines=("api",), **kwargs):
    if not api or weights != "none" or list(engines) != ["api"] or kwargs.get("lora"):
        raise ModelError(API_ONLY)
    if monitor_dir:
        import yaml
        cfg = yaml.safe_load(open(os.path.join(monitor_dir, "monitor.yaml")))
        if cfg.get("weights") != "none" or cfg.get("engines") != ["api"] or cfg.get("loras"):
            raise ModelError(API_ONLY)
    from .api_dev import start
    return start(**kwargs)
