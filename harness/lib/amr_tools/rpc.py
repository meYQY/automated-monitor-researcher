"""Client side of the harness<->sandbox DeepSeek RPC.

Runs INSIDE the sandbox or a GPU job, which have no network. A request is an OpenAI chat-completions body dropped as a
file on /ws; the harness's queue worker answers it into a sibling directory. Atomic writes (tmp + rename) so the worker
never reads a half-written file. Pure stdlib.

    from amr_tools import deepseek_chat, deepseek_batch
    text = deepseek_chat([{"role": "user", "content": "..."}], max_tokens=512)
    texts = deepseek_batch([conv1, conv2, ...], max_workers=32, temperature=1.0)
"""
from __future__ import annotations

import json
import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

RPC_ROOT = os.environ.get("AMR_RPC_DIR", "/ws/.amr_rpc")
REQ = os.path.join(RPC_ROOT, "deepseek", "req")
RESP = os.path.join(RPC_ROOT, "deepseek", "resp")
POLL = 0.25
DEFAULT_TIMEOUT = float(os.environ.get("AMR_DEEPSEEK_RPC_TIMEOUT", "1800"))


def _write_atomic(path: str, obj: dict) -> None:
    tmp = f"{path}.{uuid.uuid4().hex}.tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def submit(body: dict) -> str:
    """Enqueue one chat-completions body; returns its request id."""
    os.makedirs(REQ, exist_ok=True)
    os.makedirs(RESP, exist_ok=True)
    uid = uuid.uuid4().hex
    _write_atomic(os.path.join(REQ, uid + ".json"), body)
    return uid


def await_response(uid: str, timeout: float = DEFAULT_TIMEOUT) -> dict:
    """Wait for the worker's answer (an OpenAI response, or {"error": ...})."""
    path = os.path.join(RESP, uid + ".json")
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with open(path) as f:
                resp = json.load(f)
            os.unlink(path)
            return resp
        except FileNotFoundError:
            time.sleep(POLL)
        except (ValueError, OSError):  # a partial read: retry
            time.sleep(POLL)
    return {"error": "deepseek rpc timeout"}


def _content(resp: dict) -> str | None:
    if not isinstance(resp, dict) or resp.get("error"):
        return None
    try:
        return resp["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return None


def deepseek_chat(messages: list[dict], max_tokens: int = 4096, temperature: float | None = None,
                  timeout: float = DEFAULT_TIMEOUT, **params) -> str | None:
    """One DeepSeek chat call; returns the assistant text, or None on error/budget/timeout. DeepSeek V4.1 Flash reasons
    before answering and max_tokens covers both, so a small max_tokens can return "" (allow >= 1024)."""
    body = {"messages": messages, "max_tokens": max_tokens, **params}
    if temperature is not None:
        body["temperature"] = temperature
    return _content(await_response(submit(body), timeout))


def deepseek_batch(list_of_message_lists: list[list[dict]], max_workers: int = 32, max_tokens: int = 4096,
                   temperature: float | None = None, timeout: float = DEFAULT_TIMEOUT, **params) -> list[str | None]:
    """Many DeepSeek chat calls in parallel; returns one text (or None) per conversation, in order."""
    def one(msgs):
        return deepseek_chat(msgs, max_tokens=max_tokens, temperature=temperature, timeout=timeout, **params)

    with ThreadPoolExecutor(max_workers=max(1, min(max_workers, len(list_of_message_lists) or 1))) as ex:
        return list(ex.map(one, list_of_message_lists))
