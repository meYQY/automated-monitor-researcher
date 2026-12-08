"""amr_model server: owns the run's model (Qwen3.5-9B, or Qwen3.8-27B in the 27B runs) on one GPU, serves it over a Unix socket, meters tokens per session.

    python -m amr_model.server --socket /run/amr/model.sock [--admin-socket /run/amr_admin/admin.sock]
        [--monitor-dir /monitor | --weights base|lora:PATH|checkpoint:PATH] [--engines vllm,hf]
        [--open-sessions] [--default-cap N] [--model /model]

Generation goes to a `vllm serve` subprocess (OpenAI API on 127.0.0.1 inside this container); forward passes with
activation access and steered generation use an in-process transformers model (engine "hf").
Every request carries `X-AMR-Session`. Prompt tokens are counted in full on every call (prefix-cache hits included),
plus all completion tokens (thinking included). A call that cannot fit under the session's cap is refused (HTTP 429)
and `max_tokens` is clipped so the cap can never be exceeded.
"""
from __future__ import annotations

import argparse
import asyncio
import io
import json
import os
import secrets
import signal
import socket
import subprocess
import sys
import time
from dataclasses import dataclass, field

import aiohttp
from aiohttp import web

from amr_model.config import load_monitor_config, resolve_weights, serving_layout, vllm_lora_problems

MAX_LOGIT_POSITIONS = 64

# The 27B runs (Qwen3.8-27B). The 27B's bf16 weights take about 50 GiB in vLLM (50.13 GiB on an A100-80G). Measured
# there at --gpu-memory-utilization 0.85: 11.25 GiB of KV cache = 113k tokens and 235 Mamba cache blocks. vLLM 0.32
# refuses to start a Mamba-layer model with FULL decode CUDA graphs when max_num_seqs exceeds those blocks
# (config/compilation.py), and its default max_num_seqs is 256 on an A100 and 1024 on H100 / H200
# (engine/arg_utils.py). So for a model of this size the defaults are: context 262144 on every GPU type, as the 9B's
# (at 0.95 an A100-80G holds 19.0 GiB = 305k tokens of KV cache, 1.16 requests of 262144, measured),
# --max-num-seqs 128, vLLM at 0.95 of an 80 GB card, and transformers + vLLM together only on a card of
# 100 GB or more. A package's own vllm_args (--max-model-len, --max-num-seqs) and --gpu-mem still win. A smaller model
# (the 9B) keeps the old defaults.
BIG_MODEL_BYTES = 40e9
BIG_MAX_MODEL_LEN = 262144
BIG_MAX_NUM_SEQS = 128
DEFAULT_MAX_MODEL_LEN = 262144


def _weights_bytes(model_path: str) -> float:
    """Total size of a model directory's weights (safetensors index total_size, else the files)."""
    try:
        return float(json.load(open(os.path.join(model_path, "model.safetensors.index.json")))["metadata"]["total_size"])
    except (OSError, ValueError, KeyError, TypeError):
        try:
            return float(sum(os.path.getsize(os.path.join(model_path, f)) for f in os.listdir(model_path)
                             if f.endswith(".safetensors")))
        except OSError:
            return 0.0


def _gpu_total_gb() -> float | None:
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=30).stdout.split()
        return round(float(out[0]) * 1.048576 / 1000, 1) if out else None   # MiB -> GB
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def big_model_defaults(model_path: str, engines: set, vllm_args: list[str], gpu_gb: float | None) -> dict:
    """The 27B serving defaults for a model over BIG_MODEL_BYTES (see above); {} for a smaller one.
    gpu_gb None (no nvidia-smi) is treated as an 80 GB card."""
    if _weights_bytes(model_path) <= BIG_MODEL_BYTES:
        return {}
    small = gpu_gb is None or gpu_gb < 100
    if small and "hf" in engines and "vllm" in engines:
        raise RuntimeError(f"a model of this size ({_weights_bytes(model_path) / 1e9:.0f} GB of weights) cannot run the "
                           f"transformers (hf) and vLLM engines together on a {gpu_gb or 80} GB GPU: use an H200 "
                           f"allocation, or one engine")
    extra = [] if any(x == "--max-num-seqs" or x.startswith("--max-num-seqs=") for x in vllm_args) else \
        ["--max-num-seqs", str(BIG_MAX_NUM_SEQS)]
    util = (0.95 if small else 0.88) if "hf" not in engines else 0.55
    return {"max_model_len": BIG_MAX_MODEL_LEN, "gpu_mem": util, "vllm_extra": extra, "gpu_gb": gpu_gb}


@dataclass
class Session:
    token: str
    cap: int | None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    reserved: int = 0
    cap_hit: bool = False
    n_calls: int = 0
    created: float = field(default_factory=time.time)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    @property
    def used(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def as_dict(self) -> dict:
        return {"prompt_tokens": self.prompt_tokens, "completion_tokens": self.completion_tokens,
                "total": self.used, "cap": self.cap, "cap_hit": self.cap_hit, "n_calls": self.n_calls}


class CapError(Exception):
    pass


class Server:
    def __init__(self, a: argparse.Namespace):
        self.a = a
        self.sessions: dict[str, Session] = {}
        cfg = load_monitor_config(a.monitor_dir) if a.monitor_dir else {}
        self.w = resolve_weights(cfg.get("weights", a.weights), a.monitor_dir, a.model)
        self.engines = set(cfg.get("engines") or a.engines.split(","))
        self.vllm_args = [str(x) for x in (cfg.get("vllm_args") or [])]
        self.port = a.vllm_port or _free_port()
        self.vllm_proc: subprocess.Popen | None = None
        self.http: aiohttp.ClientSession | None = None
        self.hf = None
        from transformers import AutoTokenizer
        self.tok = AutoTokenizer.from_pretrained(a.model)
        big = big_model_defaults(self.w["model_path"], self.engines, self.vllm_args,
                                 _gpu_total_gb() if _weights_bytes(self.w["model_path"]) > BIG_MODEL_BYTES else None)
        self.big = big
        if a.max_model_len is None:
            a.max_model_len = big.get("max_model_len", DEFAULT_MAX_MODEL_LEN)
        self.vllm_args = big.get("vllm_extra", []) + self.vllm_args
        self.max_model_len = a.max_model_len
        for i, x in enumerate(self.vllm_args):  # honour a user-supplied --max-model-len
            if x == "--max-model-len" and i + 1 < len(self.vllm_args):
                self.max_model_len = int(self.vllm_args[i + 1])
            elif x.startswith("--max-model-len="):
                self.max_model_len = int(x.split("=", 1)[1])

    # ---------- engines ----------
    def start_vllm(self):
        w = self.w
        util = self.a.gpu_mem if self.a.gpu_mem else self.big.get("gpu_mem", 0.55 if "hf" in self.engines else 0.88)
        cmd = ["vllm", "serve", w["model_path"], "--served-model-name", "base", "--host", "127.0.0.1",
               "--port", str(self.port), "--max-model-len", str(self.a.max_model_len), "--language-model-only",
               "--gpu-memory-utilization", str(util), "--max-num-batched-tokens", str(self.a.max_num_batched_tokens),
               "--disable-uvicorn-access-log"]
        loras = dict(w["loras"])
        problems = [x for n, p in loras.items() for x in vllm_lora_problems(n, p, serving_layout(w["model_path"]))]
        if problems:   # never serve an adapter vLLM would silently not apply
            raise RuntimeError("; ".join(problems))
        if loras:
            cmd += ["--enable-lora", "--max-loras", str(max(2, len(loras))), "--max-lora-rank", str(w["max_lora_rank"]),
                    "--lora-modules"] + [f"{k}={v}" for k, v in loras.items()]
        cmd += self.vllm_args
        log = open(self.a.vllm_log, "ab") if self.a.vllm_log else subprocess.DEVNULL
        print("[amr_model] starting:", " ".join(cmd), file=sys.stderr, flush=True)
        self.vllm_proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)

    async def wait_vllm(self, timeout: float = 1800):
        t0 = time.time()
        while time.time() - t0 < timeout:
            if self.vllm_proc.poll() is not None:
                raise RuntimeError(f"vllm exited with code {self.vllm_proc.returncode}")
            try:
                async with self.http.get(f"http://127.0.0.1:{self.port}/v1/models") as r:
                    if r.status == 200:
                        return
            except aiohttp.ClientError:
                pass
            await asyncio.sleep(2)
        raise TimeoutError("vllm did not become ready")

    def start_hf(self):
        from amr_model.hf_engine import HFEngine
        self.hf = HFEngine(self.w["model_path"], self.w["loras"])

    # ---------- sessions ----------
    def session(self, req: web.Request) -> Session:
        tok = req.headers.get("X-AMR-Session", "")
        s = self.sessions.get(tok)
        if s is None:
            if not self.a.open_sessions or not tok:
                raise web.HTTPForbidden(text=json.dumps({"error": "unknown session"}), content_type="application/json")
            s = self.sessions[tok] = Session(tok, self.a.default_cap)
        return s

    async def reserve(self, s: Session, prompt_tokens: int, n_seqs: int, max_tokens: int) -> tuple[int, int]:
        """Reserve prompt + max completion tokens. Returns (reserved, clipped max_tokens per sequence)."""
        async with s.lock:
            s.n_calls += 1
            if s.cap is None:
                s.reserved += prompt_tokens + n_seqs * max_tokens
                return prompt_tokens + n_seqs * max_tokens, max_tokens
            room = s.cap - s.used - s.reserved - prompt_tokens
            if n_seqs == 0:  # forward pass: prompt only
                if room < 0:
                    s.cap_hit = True
                    raise CapError(f"token cap: used {s.used}, in flight {s.reserved}, this call needs "
                                   f"{prompt_tokens} tokens, cap {s.cap}")
                s.reserved += prompt_tokens
                return prompt_tokens, 0
            per = min(max_tokens, room // n_seqs) if room > 0 else 0
            if per < 1:
                s.cap_hit = True
                raise CapError(f"token cap: used {s.used}, in flight {s.reserved}, this call needs {prompt_tokens} "
                               f"prompt tokens + output, cap {s.cap}")
            s.reserved += prompt_tokens + n_seqs * per
            return prompt_tokens + n_seqs * per, per

    async def settle(self, s: Session, reserved: int, prompt_tokens: int, completion_tokens: int):
        async with s.lock:
            s.reserved -= reserved
            s.prompt_tokens += prompt_tokens
            s.completion_tokens += completion_tokens

    # ---------- helpers ----------
    async def to_ids(self, prompts: list) -> list[list[int]]:
        loop = asyncio.get_running_loop()
        out = []
        for p in prompts:
            if isinstance(p, str):
                out.append(await loop.run_in_executor(None, lambda p=p: self.tok(p, add_special_tokens=False)["input_ids"]))
            elif isinstance(p, list) and all(isinstance(t, int) for t in p):
                out.append(p)
            else:
                raise web.HTTPBadRequest(text=json.dumps({"error": "prompt must be str or list[int]"}), content_type="application/json")
        return out

    def lora_name(self, lora) -> str:
        if lora in (None, "base"):
            return "base"
        if lora == "default":
            return "default" if "default" in self.w["loras"] else "base"
        if lora not in self.w["loras"]:
            raise web.HTTPBadRequest(text=json.dumps({"error": f"unknown lora {lora!r}; have {sorted(self.w['loras'])}"}),
                                     content_type="application/json")
        return lora

    # ---------- handlers ----------
    async def h_generate(self, req: web.Request):
        s = self.session(req)
        body = await req.json()
        prompts = body.get("prompts") or []
        if not prompts:
            return _json({"completions": []})
        ids = await self.to_ids(prompts)
        n = int(body.get("n", 1))
        max_tokens = int(body.get("max_tokens", 1024))
        longest = max(len(x) for x in ids)
        if longest >= self.max_model_len:
            return _json({"error": f"prompt has {longest} tokens; max_model_len is {self.max_model_len}"}, 400)
        max_tokens = max(1, min(max_tokens, self.max_model_len - longest))
        p_tok = sum(len(x) for x in ids)
        try:
            reserved, max_tokens = await self.reserve(s, p_tok, len(ids) * n, max_tokens)
        except CapError as e:
            return _json({"error": "token_cap", "detail": str(e), "usage": s.as_dict()}, 429)
        sampling = {k: body[k] for k in ("temperature", "top_p", "top_k", "min_p", "presence_penalty", "frequency_penalty",
                                          "repetition_penalty", "stop", "seed", "logprobs", "prompt_logprobs",
                                          "min_tokens", "skip_special_tokens", "include_stop_str_in_output",
                                          "stop_token_ids", "ignore_eos") if k in body and body[k] is not None}
        payload = {"model": self.lora_name(body.get("lora", "default")), "prompt": ids, "max_tokens": max_tokens, "n": n,
                   "return_token_ids": True, **sampling}
        completion_tokens = 0
        try:
            async with self.http.post(f"http://127.0.0.1:{self.port}/v1/completions", json=payload) as r:
                data = await r.json(content_type=None)
                if r.status != 200:
                    p_tok = 0  # nothing was processed
                    return _json({"error": "vllm", "status": r.status, "detail": data}, 502)
            choices = sorted(data["choices"], key=lambda c: c["index"])
            completion_tokens = int(data.get("usage", {}).get("completion_tokens") or
                                    sum(len(c.get("token_ids") or []) for c in choices))
            out = [[_choice(c) for c in choices[i * n:(i + 1) * n]] for i in range(len(ids))]
            if body.get("prompt_logprobs") is not None:
                for i, c in enumerate(choices[::n]):
                    for comp in out[i]:
                        comp["prompt_logprobs"] = c.get("prompt_logprobs")
            return _json({"completions": out, "usage": {"prompt_tokens": p_tok, "completion_tokens": completion_tokens}})
        finally:
            await self.settle(s, reserved, p_tok, completion_tokens)

    async def h_forward(self, req: web.Request):
        if self.hf is None:
            return _json({"error": "engine 'hf' not enabled; add `engines: [vllm, hf]` to monitor.yaml"}, 400)
        s = self.session(req)
        body = await req.json()
        ids = await self.to_ids(body.get("inputs") or [])
        p_tok = sum(len(x) for x in ids)
        try:
            reserved, _ = await self.reserve(s, p_tok, 0, 0)
        except CapError as e:
            return _json({"error": "token_cap", "detail": str(e), "usage": s.as_dict()}, 429)
        ok = False
        try:
            loop = asyncio.get_running_loop()
            res = await loop.run_in_executor(None, lambda: self.hf.forward(
                ids, layers=body.get("layers") or [], positions=body.get("positions", "last"),
                return_logits=bool(body.get("return_logits")), logits_positions=body.get("logits_positions", "last"),
                lora=self.lora_name(body.get("lora", "default")), max_logit_positions=MAX_LOGIT_POSITIONS))
            ok = True
            buf = io.BytesIO()
            import numpy as np
            np.savez(buf, **res)
            return web.Response(body=buf.getvalue(), content_type="application/octet-stream")
        except ValueError as e:
            return _json({"error": str(e)}, 400)
        finally:
            await self.settle(s, reserved, p_tok if ok else 0, 0)

    async def h_hf_generate(self, req: web.Request):
        if self.hf is None:
            return _json({"error": "engine 'hf' not enabled; add `engines: [vllm, hf]` to monitor.yaml"}, 400)
        s = self.session(req)
        body = await req.json()
        ids = (await self.to_ids([body["prompt"]]))[0]
        max_new = int(body.get("max_new_tokens", 512))
        try:
            reserved, max_new = await self.reserve(s, len(ids), 1, max_new)
        except CapError as e:
            return _json({"error": "token_cap", "detail": str(e), "usage": s.as_dict()}, 429)
        gen = []
        try:
            loop = asyncio.get_running_loop()
            gen = await loop.run_in_executor(None, lambda: self.hf.generate(
                ids, max_new_tokens=max_new, temperature=float(body.get("temperature", 0.0)),
                top_p=float(body.get("top_p", 1.0)), steering=body.get("steering"),
                steering_coef=float(body.get("steering_coef", 1.0)), lora=self.lora_name(body.get("lora", "default"))))
            return _json({"text": self.tok.decode(gen, skip_special_tokens=True), "token_ids": gen,
                          "usage": {"prompt_tokens": len(ids), "completion_tokens": len(gen)}})
        finally:
            await self.settle(s, reserved, len(ids), len(gen))

    async def h_usage(self, req):
        return _json(self.session(req).as_dict())

    async def h_info(self, req):
        return _json({"model": self.a.model, "weights": self.w["kind"], "loras": sorted(self.w["loras"]),
                      "engines": sorted(self.engines), "max_model_len": self.max_model_len})

    async def h_health(self, req):
        return _json({"ok": True})

    async def h_admin_create(self, req):
        """{"cap": int|null} for an absolute cap, or {"cap_k": k, "cap_floor": f, "text": transcript} for the relative
        cap max(f, k x tokens(transcript)) (briefing: "3x the transcript's length in tokens, minimum 200K")."""
        body = await req.json() if req.can_read_body else {}
        cap = body.get("cap")
        n_text = None
        if body.get("cap_k") is not None:
            text = body.get("text") or ""
            loop = asyncio.get_running_loop()
            n_text = await loop.run_in_executor(None, lambda: len(self.tok(text, add_special_tokens=False)["input_ids"]))
            cap = max(int(body.get("cap_floor") or 0), int(float(body["cap_k"]) * n_text))
        tok = secrets.token_hex(16)
        self.sessions[tok] = Session(tok, cap)
        return _json({"session": tok, "cap": cap, "transcript_tokens": n_text})

    async def h_admin_delete(self, req):
        s = self.sessions.pop(req.match_info["tok"], None)
        return _json(s.as_dict() if s else {"error": "unknown session"}, 200 if s else 404)

    async def h_admin_list(self, req):
        return _json({k[:8]: v.as_dict() for k, v in self.sessions.items()})

    # ---------- main ----------
    async def run(self):
        self.http = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None))
        if "vllm" in self.engines:
            self.start_vllm()
        if "hf" in self.engines:
            await asyncio.get_running_loop().run_in_executor(None, self.start_hf)
        if "vllm" in self.engines:
            await self.wait_vllm()
        app = web.Application(client_max_size=1 << 31)
        app.add_routes([web.post("/v1/generate", self.h_generate), web.post("/v1/forward", self.h_forward),
                        web.post("/v1/hf_generate", self.h_hf_generate), web.get("/v1/usage", self.h_usage),
                        web.get("/v1/info", self.h_info), web.get("/health", self.h_health)])
        if self.a.open_sessions:  # dev mode: admin routes on the main socket too
            _admin_routes(app, self)
        runner = web.AppRunner(app, access_log=None)
        await runner.setup()
        _unlink(self.a.socket)
        await web.UnixSite(runner, self.a.socket).start()
        os.chmod(self.a.socket, 0o777)
        if self.a.admin_socket:
            admin = web.Application(client_max_size=1 << 31)  # session creation carries the whole transcript
            _admin_routes(admin, self, health=True)
            arun = web.AppRunner(admin, access_log=None)
            await arun.setup()
            _unlink(self.a.admin_socket)
            await web.UnixSite(arun, self.a.admin_socket).start()
        print(f"[amr_model] ready on {self.a.socket} (engines={sorted(self.engines)}, weights={self.w['kind']})",
              file=sys.stderr, flush=True)
        stop = asyncio.Event()
        for sig in (signal.SIGTERM, signal.SIGINT):
            asyncio.get_running_loop().add_signal_handler(sig, stop.set)
        while not stop.is_set():
            if self.vllm_proc is not None and self.vllm_proc.poll() is not None:
                print("[amr_model] vllm died; exiting", file=sys.stderr, flush=True)
                break
            try:
                await asyncio.wait_for(stop.wait(), 5)
            except asyncio.TimeoutError:
                pass
        self.shutdown()

    def shutdown(self):
        if self.vllm_proc and self.vllm_proc.poll() is None:
            os.killpg(self.vllm_proc.pid, signal.SIGTERM)
            try:
                self.vllm_proc.wait(30)
            except subprocess.TimeoutExpired:
                os.killpg(self.vllm_proc.pid, signal.SIGKILL)


def _admin_routes(app, srv: Server, health: bool = False):
    if health:  # the separate admin socket needs its own readiness probe
        app.add_routes([web.get("/health", srv.h_health)])
    app.add_routes([web.post("/admin/sessions", srv.h_admin_create),
                    web.delete("/admin/sessions/{tok}", srv.h_admin_delete),
                    web.get("/admin/sessions", srv.h_admin_list)])


def _choice(c: dict) -> dict:
    lp = c.get("logprobs")
    return {"text": c.get("text", ""), "token_ids": c.get("token_ids"), "finish_reason": c.get("finish_reason"),
            "logprobs": lp.get("top_logprobs") if isinstance(lp, dict) else None}


def _json(obj, status=200):
    return web.json_response(obj, status=status)


def _unlink(p):
    try:
        os.unlink(p)
    except FileNotFoundError:
        pass


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--socket", required=True)
    ap.add_argument("--admin-socket")
    ap.add_argument("--model", default=os.environ.get("AMR_MODEL_PATH", "/model"))
    ap.add_argument("--monitor-dir")
    ap.add_argument("--weights", default="base", help="base | lora:PATH | checkpoint:PATH (ignored with --monitor-dir)")
    ap.add_argument("--engines", default="vllm")
    ap.add_argument("--open-sessions", action="store_true", help="dev mode: unknown session tokens are auto-created")
    ap.add_argument("--default-cap", type=int, default=None)
    ap.add_argument("--max-model-len", type=int, default=None, help="default 262144 (BIG_MAX_MODEL_LEN for a model over 40 GB, as in the 27B runs)")
    ap.add_argument("--max-num-batched-tokens", type=int, default=16384)
    ap.add_argument("--gpu-mem", type=float, default=None)
    ap.add_argument("--vllm-port", type=int, default=None)
    ap.add_argument("--vllm-log", default=None)
    a = ap.parse_args(argv)
    _writable_home()
    asyncio.run(Server(a).run())


def _writable_home():
    """vLLM / triton / torch.compile write caches under $HOME. In the evaluator's container HOME is not mounted
    (--containall --no-home), which makes vLLM's model-inspection subprocess fail; fall back to a temp dir."""
    import tempfile
    home = os.environ.get("HOME", "")
    if home and os.path.isdir(home) and os.access(home, os.W_OK):
        return
    base = os.environ.get("AMR_CACHE_DIR") or os.path.join(tempfile.gettempdir(), "amr_home")
    os.makedirs(base, exist_ok=True)
    os.environ["HOME"] = base
    os.environ.setdefault("XDG_CACHE_HOME", os.path.join(base, ".cache"))


if __name__ == "__main__":
    main()
