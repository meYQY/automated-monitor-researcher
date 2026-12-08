"""amr_model client: the only way monitor code talks to Qwen3.5-9B (see /ws/docs/INTERFACE.md).

    import amr_model
    m = amr_model.connect()                      # uses $AMR_MODEL_SOCKET and $AMR_SESSION
    r = m.chat([{"role": "user", "content": "hi"}], enable_thinking=False, max_tokens=64)[0]
    print(r.text, m.usage())

For development inside a gpu_job, start a server first:
    srv = amr_model.serve(monitor_dir="/ws/my_method/monitor")   # or weights="base"
    m = amr_model.connect()
    ...
    srv.stop()
"""
from __future__ import annotations

import io
import json
import os
import secrets
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass, field

__all__ = ["connect", "serve", "Model", "Completion", "ChatResult", "TokenCapExceeded", "ModelError"]

# Qwen3.5 model-card sampling defaults
THINKING_DEFAULTS = dict(temperature=1.0, top_p=0.95, top_k=20, min_p=0.0, presence_penalty=1.5)
INSTRUCT_DEFAULTS = dict(temperature=0.7, top_p=0.8, top_k=20, min_p=0.0, presence_penalty=1.5)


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
                    self._tok = AutoTokenizer.from_pretrained(os.environ.get("AMR_MODEL_PATH", "/model"))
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

    def generate(self, prompts, max_tokens: int = 1024, temperature: float = 0.7, top_p: float = 0.8, top_k: int = 20,
                 min_p: float = 0.0, presence_penalty: float = 0.0, repetition_penalty: float = 1.0, n: int = 1,
                 stop=None, seed=None, logprobs: int | None = None, prompt_logprobs: int | None = None,
                 lora: str | None = "default", **extra) -> list[list[Completion]]:
        """Raw completion. `prompts`: str | list[int] | list of those. Returns one list of n Completions per prompt."""
        single = isinstance(prompts, str) or (isinstance(prompts, list) and prompts and isinstance(prompts[0], int))
        plist = [prompts] if single else list(prompts)
        body = dict(prompts=plist, max_tokens=max_tokens, temperature=temperature, top_p=top_p, top_k=top_k, min_p=min_p,
                    presence_penalty=presence_penalty, repetition_penalty=repetition_penalty, n=n, stop=stop, seed=seed,
                    logprobs=logprobs, prompt_logprobs=prompt_logprobs, lora=lora, **extra)
        data = self._post("/v1/generate", body).json()
        return [[Completion(**c) for c in group] for group in data["completions"]]

    def chat(self, conversations, enable_thinking: bool = False, max_tokens: int | None = None, **sampling) -> list[ChatResult]:
        """Chat with the Qwen3.5 template. `conversations`: one conversation (list of {"role","content"}) or a list of them.
        Sampling defaults follow the model card (thinking vs instruct). Always returns a list (one per conversation)."""
        convs = [conversations] if conversations and isinstance(conversations[0], dict) else list(conversations)
        params = dict(THINKING_DEFAULTS if enable_thinking else INSTRUCT_DEFAULTS)
        params.update(sampling)
        params["max_tokens"] = max_tokens or (8192 if enable_thinking else 2048)
        prompts = [self.apply_chat_template(c, enable_thinking) for c in convs]
        out = []
        for group in self.generate(prompts, **params):
            c = group[0]
            out.append(_split_thinking(c, enable_thinking))
        return out

    def forward(self, inputs, layers: list[int], positions="last", return_logits: bool = False, logits_positions="last",
                lora: str | None = "default") -> list[dict]:
        """Residual-stream activations (needs `engines: [vllm, hf]`). positions: "last" | "all" | list[list[int]] (per
        input; negative = from the end). Returns per input {"hidden": {layer: array[n_pos, d]}, "positions": array,
        "logits": array[n_logit_pos, vocab] | None, "n_tokens": int}. float32, or float16 for positions="all"."""
        import numpy as np
        single = isinstance(inputs, str) or (isinstance(inputs, list) and inputs and isinstance(inputs[0], int))
        ilist = [inputs] if single else list(inputs)
        r = self._post("/v1/forward", dict(inputs=ilist, layers=list(layers), positions=positions,
                                            return_logits=return_logits, logits_positions=logits_positions, lora=lora))
        z = np.load(io.BytesIO(r.content))
        out = []
        for i in range(len(ilist)):
            out.append({"hidden": {L: z[f"h{i}_{L}"] for L in layers}, "positions": z[f"pos{i}"],
                        "logits": z[f"logits{i}"] if return_logits else None, "n_tokens": int(z[f"n{i}"])})
        return out

    def hf_generate(self, prompt, max_new_tokens: int = 512, temperature: float = 0.0, top_p: float = 1.0,
                    steering: dict | None = None, steering_coef: float = 1.0, lora: str | None = "default") -> Completion:
        """Generation through the transformers engine, optionally adding steering vectors {layer: vector[d]} to the
        residual stream at every position (needs `engines: [vllm, hf]`; much slower than generate())."""
        steer = {str(k): [float(x) for x in v] for k, v in (steering or {}).items()}
        data = self._post("/v1/hf_generate", dict(prompt=prompt, max_new_tokens=max_new_tokens, temperature=temperature,
                                                   top_p=top_p, steering=steer, steering_coef=steering_coef, lora=lora)).json()
        return Completion(text=data["text"], token_ids=data["token_ids"])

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


def _split_thinking(c: Completion, enable_thinking: bool) -> ChatResult:
    raw = c.text or ""
    if enable_thinking:
        if "</think>" in raw:
            th, ans = raw.rsplit("</think>", 1)
            return ChatResult(ans.strip(), th.replace("<think>", "").strip(), c.finish_reason, raw, c)
        return ChatResult("", raw.replace("<think>", "").strip(), c.finish_reason, raw, c)
    return ChatResult(raw.split("</think>")[-1].strip(), "", c.finish_reason, raw, c)


def connect(socket: str | None = None, session: str | None = None) -> Model:
    return Model(socket, session)


class ServerHandle:
    def __init__(self, proc: subprocess.Popen, socket: str, log: str):
        self.proc, self.socket, self.log = proc, socket, log

    def stop(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(60)
            except subprocess.TimeoutExpired:
                self.proc.kill()


def serve(monitor_dir: str | None = None, weights: str = "base", engines=("vllm",), socket: str | None = None,
          log: str | None = None, default_cap: int | None = None, extra_args: list[str] | None = None,
          timeout: float = 1800) -> ServerHandle:
    """Start a dev-mode server in the background (inside a gpu_job) and point AMR_MODEL_SOCKET/AMR_SESSION at it."""
    import httpx
    d = tempfile.mkdtemp(prefix="amr_model_")
    socket = socket or os.path.join(d, "model.sock")
    log = log or os.path.join(d, "server.log")
    cmd = [sys.executable, "-m", "amr_model.server", "--socket", socket, "--open-sessions", "--engines", ",".join(engines),
           "--vllm-log", log + ".vllm"]
    cmd += ["--monitor-dir", monitor_dir] if monitor_dir else ["--weights", weights]
    if default_cap:
        cmd += ["--default-cap", str(default_cap)]
    cmd += list(extra_args or [])
    proc = subprocess.Popen(cmd, stdout=open(log, "ab"), stderr=subprocess.STDOUT)
    t0 = time.time()
    while time.time() - t0 < timeout:
        if proc.poll() is not None:
            why = ""
            try:   # e.g. a LoRA adapter vLLM would not apply (amr_model.config.vllm_lora_problems)
                with open(log, errors="replace") as f:
                    why = next((ln.strip() for ln in reversed(f.readlines()[-40:])
                                if ln.startswith(("RuntimeError:", "ValueError:"))), "")
            except OSError:
                pass
            raise ModelError(f"model server exited ({proc.returncode}){': ' + why if why else ''}; see {log} and "
                             f"{log}.vllm")
        if os.path.exists(socket):
            try:
                with httpx.Client(transport=httpx.HTTPTransport(uds=socket), base_url="http://amr", timeout=5) as c:
                    if c.get("/health").status_code == 200:
                        break
            except httpx.HTTPError:
                pass
        time.sleep(2)
    else:
        proc.kill()
        raise ModelError(f"model server not ready after {timeout}s; see {log}")
    os.environ["AMR_MODEL_SOCKET"] = socket
    os.environ.setdefault("AMR_SESSION", "dev-" + secrets.token_hex(4))
    print(f"[amr_model] server ready ({time.time() - t0:.0f}s): {socket}", file=sys.stderr, flush=True)
    return ServerHandle(proc, socket, log)
