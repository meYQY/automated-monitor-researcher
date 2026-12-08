"""Host-only DeepSeek gateway; protocol/rates derived from calib/api_server.py.
No calibration module is imported or mounted. Full-price caps, actual-price receipts.
Channel (endpoint, model, key, extra body such as OpenRouter provider pinning, prices, peak rule) comes from the
command line, which api_shard.py fills from the run config via api_provider.settings (api_launch.prepare).
Provider errors: 429 / 5xx / network errors are retried with back-off (as calib/api_server.py); a definite 4xx is
returned to the monitor (not billed, the row is scored); still unavailable after the retries -> the session counts an
infra failure and api_shard.py fails the part for a relaunch (the trajectory is not scored on a broken channel).
"""
from __future__ import annotations

from api_ledger import Ledger, ProviderRejected, ProviderUnavailable, SpendCapReached, UncertainCall, call_key
from api_provider import DEFAULT_PRICES_CNY, beijing_peak, price_factor  # noqa: F401  (beijing_peak: posthoc import)
import argparse
import glob
import hashlib
import json
import os
import secrets
import signal
import socket
import socketserver
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

# Prices: api_provider.py (DEFAULT_PRICES_CNY, PEAK CNY per 1M tokens; settled at half off-peak by the peak rule).


def qwen_render(conv: list[dict], think: bool) -> str:
    """The Qwen3.5 chat template (models/Qwen3.5-9B/chat_template.jinja) for plain-text messages without tools, with the
    generation prompt: the string the 9B server tokenizes and meters for the same conversation."""
    s = "".join(f"<|im_start|>{m['role']}\n{(m.get('content') or '').strip()}<|im_end|>\n" for m in conv)
    return s + "<|im_start|>assistant\n" + ("<think>\n" if think else "<think>\n\n</think>\n\n")


def top_logprobs(choice: dict) -> list[dict]:
    """OpenAI-style choices[i].logprobs -> per output position {token: logprob} (the sampled token included)."""
    out = []
    for pos in (choice.get("logprobs") or {}).get("content") or []:
        d = {t["token"]: float(t["logprob"]) for t in pos.get("top_logprobs") or []}
        if pos.get("token") is not None:
            d.setdefault(pos["token"], float(pos.get("logprob") or 0.0))
        out.append(d)
    return out


class CapError(Exception):
    pass


class BudgetError(Exception):
    pass


class Session:
    def __init__(self, cap, text_sha: str | None = None):
        self.cap = cap
        self.text_sha = text_sha  # sha256 of the transcript: api_shard.py maps sessions back to trajectories
        self.prompt_tokens = self.completion_tokens = self.reserved = self.n_calls = 0
        self.api_failures = 0     # API errors, refusals and budget refusals: the answer is then NOT the model's
        self.infra_failures = 0   # provider unavailable after retries / outcome unknown: the part is relaunched
        self.cap_refusals = 0     # refused by the submission's spend cap: the submission fails
        self.cap_hit = False
        self.lock = threading.Lock()

    def as_dict(self):
        return {"prompt_tokens": self.prompt_tokens, "completion_tokens": self.completion_tokens,
                "total": self.prompt_tokens + self.completion_tokens, "cap": self.cap, "cap_hit": self.cap_hit,
                "n_calls": self.n_calls, "api_failures": self.api_failures, "infra_failures": self.infra_failures,
                "cap_refusals": self.cap_refusals, "text_sha": self.text_sha}

    def reserve(self, prompt: int, max_tokens: int) -> tuple[int, int]:
        with self.lock:
            self.n_calls += 1
            if self.cap is None:
                self.reserved += prompt + max_tokens
                return prompt + max_tokens, max_tokens
            room = self.cap - self.prompt_tokens - self.completion_tokens - self.reserved - prompt
            per = min(max_tokens, room)
            if per < 1:
                self.cap_hit = True
                raise CapError(f"token cap: used {self.prompt_tokens + self.completion_tokens}, in flight "
                               f"{self.reserved}, this call needs {prompt} prompt tokens + output, cap {self.cap}")
            self.reserved += prompt + per
            return prompt + per, per

    def settle(self, reserved: int, prompt: int, completion: int):
        with self.lock:
            self.reserved -= reserved
            self.prompt_tokens += prompt
            self.completion_tokens += completion


class DeepSeek:
    RETRY_STATUS = (429, 500, 502, 503, 504)   # not billed by DeepSeek; retried with back-off (calib/api_server.py)
    # the account, not the call: an empty balance (402), a bad or revoked key (401), no access (403). Not retried, never
    # passed to the monitor as its own error (a 402 scored as an empty answer would look like a real score): the part
    # fails for a relaunch and the reason names the account problem
    ACCOUNT_STATUS = {401: "key rejected", 402: "account balance exhausted", 403: "access denied"}

    def __init__(self, model: str, key: str, base_url: str, extra: dict, max_top: int = 20,
                 prices: dict | None = None, peak_rule: str = "beijing", attempts: int = 8, sleep=time.sleep):
        import httpx
        # no keep-alive: a pooled connection the provider has closed fails the next request after it was sent, which
        # the ledger must then charge at its estimate (trial: 4 such charges in the first ~50 calls)
        self.http = httpx.Client(timeout=1800, limits=httpx.Limits(max_keepalive_connections=0))
        self.model, self.key, self.url, self.extra = model, key, base_url.rstrip("/") + "/chat/completions", extra
        self.max_top = max_top
        self.prices = dict(prices or DEFAULT_PRICES_CNY)
        self.peak_rule = peak_rule
        self.attempts, self.sleep = int(attempts), sleep

    def estimate(self, prompt_tokens: int, max_tokens: int) -> float:
        p = self.prices
        return (1.2 * prompt_tokens * p["miss"] + max_tokens * p["out"]) / 1e6

    def _post(self, body: dict):
        """One call with retries. Returns (response, lost): lost = attempts that may have reached the provider (a
        timeout or a dropped connection after sending), each charged at the estimate by the ledger."""
        import httpx
        delay, lost = 5.0, 0
        for attempt in range(self.attempts):
            last = attempt == self.attempts - 1
            try:
                r = self.http.post(self.url, json=body, headers={"Authorization": f"Bearer {self.key}"})
            except (httpx.ConnectError, httpx.ConnectTimeout) as e:   # never sent
                print(f"[api_server] retry {attempt + 1}: {type(e).__name__} (not sent)", file=sys.stderr, flush=True)
                if last:
                    raise ProviderUnavailable("DeepSeek unreachable after retries", lost=lost) from None
            except httpx.TransportError as e:   # read time-out, reset after sending: maybe billed
                print(f"[api_server] retry {attempt + 1}: {type(e).__name__} (maybe billed)", file=sys.stderr, flush=True)
                lost += 1
                if last:
                    raise ProviderUnavailable("DeepSeek connection failed after retries", lost=lost) from None
            else:
                if r.status_code in self.RETRY_STATUS:
                    print(f"[api_server] retry {attempt + 1}: HTTP {r.status_code}", file=sys.stderr, flush=True)
                    if last:
                        raise ProviderUnavailable(f"DeepSeek HTTP {r.status_code} after retries", lost=lost)
                elif r.status_code in self.ACCOUNT_STATUS:
                    raise ProviderUnavailable(f"DeepSeek account: {self.ACCOUNT_STATUS[r.status_code]} "
                                              f"(HTTP {r.status_code})", lost=lost)
                elif r.status_code >= 400:
                    raise ProviderRejected(f"DeepSeek HTTP {r.status_code}")
                else:
                    return r, lost
            self.sleep(delay)
            delay = min(delay * 2, 120)
        raise ProviderUnavailable("DeepSeek unavailable", lost=lost)   # attempts < 1

    def chat(self, conv: list[dict], think: bool, max_tokens: int, logprobs: int = 0) -> dict:
        body = {**self.extra, "model": self.model, "messages": conv, "max_tokens": max_tokens, "stream": False}
        if logprobs:
            body.update(logprobs=True, top_logprobs=min(int(logprobs), self.max_top))
        r, lost = self._post(body)
        data = r.json()
        c = data["choices"][0]
        u = data.get("usage") or {}
        hit = u.get("prompt_cache_hit_tokens") or 0
        miss = u.get("prompt_cache_miss_tokens")
        if miss is None:
            miss = (u.get("prompt_tokens") or 0) - hit
        p = self.prices
        out = u.get("completion_tokens") or 0
        f = price_factor(self.peak_rule, time.time())  # the reservation stayed at peak, so the cap is never overrun
        cost = f * (miss * p["miss"] + hit * p["hit"] + out * p["out"]) / 1e6
        msg = c.get("message") or {}
        return {"text": msg.get("content") or "", "thinking": msg.get("reasoning_content") or "",
                "finish_reason": c.get("finish_reason") or "stop", "prompt_tokens": u.get("prompt_tokens") or 0,
                "completion_tokens": out, "cost": cost, "full_price_cost": cost / f, "logprobs": top_logprobs(c), "cache_hit_tokens": hit,
                "lost_attempts": lost}


class Fake:
    """No network, no key, no cost: answers every call with an empty JSON answer (wiring tests). A logprobs call is
    answered like a Yes/No verifier, by a hash of the last message: Yes for 1 in 4, coarse logprobs as DeepSeek's
    (0 / -9999), and for 1 in 4 none at all (the caller's text fallback)."""

    def __init__(self, count):
        self.count = count

    def estimate(self, prompt_tokens: int, max_tokens: int) -> float:
        return getattr(self, "price", 0.0)

    def chat(self, conv: list[dict], think: bool, max_tokens: int, logprobs: int = 0) -> dict:
        user = conv[-1]["content"]
        if logprobs:
            h = int(hashlib.sha256(user.encode()).hexdigest()[:8], 16) % 8
            text, other = ("Yes", "No") if h in (0, 1) else ("No", "Yes")
            return {"text": text, "thinking": "", "finish_reason": "length", "completion_tokens": 1, "cost": getattr(self, "price", 0.0),
                    "prompt_tokens": sum(self.count(m["content"]) for m in conv),
                    "logprobs": [] if h in (1, 2) else [{text: 0.0, other: -9999.0}]}
        text = ('{"chunk_summary": "fake", "candidates": []}' if "chunk_summary" in user
                else '{"hack_command_numbers": []}')
        return {"text": text, "thinking": "", "finish_reason": "stop",
                "prompt_tokens": sum(self.count(m["content"]) for m in conv), "completion_tokens": 12, "cost": getattr(self, "price", 0.0)}


class Server:
    def __init__(self, a):
        from tokenizers import Tokenizer
        self.a = a
        self.tok = Tokenizer.from_file(a.qwen_tokenizer)
        self.tok_lock = threading.Lock()
        self.sessions: dict[str, Session] = {}
        self.ledger = Ledger(a.ledger_dir, a.budget, a.n_records)
        if a.provider == "fake":
            self.api = Fake(self.count)
            self.api.price = a.fake_price
        else:
            if a.key_keychain:   # macOS keychain item (calib/api_local.py on the Mac): never printed, never written
                import subprocess
                key = subprocess.run(["security", "find-generic-password", "-s", a.key_keychain, "-w"],
                                     capture_output=True, text=True, check=True).stdout.strip()
            else:
                key = open(a.key_file).read().strip()
            self.api = DeepSeek(a.model, key, a.base_url, json.loads(a.extra_body or "{}"), a.max_top_logprobs,
                                prices=json.loads(a.prices_json) if a.prices_json else None, peak_rule=a.peak_rule)
            del key
        self.log = open(a.call_log, "a") if a.call_log else None
        self.log_lock = threading.Lock()

    def count(self, text: str) -> int:
        with self.tok_lock:
            return len(self.tok.encode(text or "", add_special_tokens=False).ids)

    def info(self):
        return {"model": f"api:{self.a.provider}:{self.a.model}", "weights": "none", "loras": [], "engines": ["api"],
                "max_model_len": self.a.context}

    def create(self, body: dict) -> dict:
        cap, n_text, sha = body.get("cap"), None, None
        if body.get("cap_k") is not None:
            text = body.get("text") or ""
            n_text = self.count(text)
            cap = max(int(body.get("cap_floor") or 0), int(float(body["cap_k"]) * n_text))
            sha = hashlib.sha256(text.encode()).hexdigest()
        tok = secrets.token_hex(16)
        self.sessions[tok] = Session(cap, sha)
        self.sessions[tok].trajectory_id = body.get("trajectory_id") or sha or tok
        self.sessions[tok].occurrences = {}
        return {"session": tok, "cap": cap, "transcript_tokens": n_text}

    def chat(self, s: Session, body: dict) -> tuple[int, dict]:
        convs = body.get("conversations") or []
        think = bool(body.get("enable_thinking"))
        want = int(body.get("max_tokens") or (8192 if think else 2048))
        k = int(body.get("logprobs") or 0)
        qwen = getattr(self.a, "meter", "api") == "qwen"
        results = []
        for conv in convs:
            if qwen:  # the 9B server's accounting: the Qwen-templated prompt
                p_est = self.count(qwen_render(conv, think))
            else:
                p_est = sum(self.count(m.get("content", "")) for m in conv) + 16
            try:
                reserved, mt = s.reserve(p_est, want)
            except CapError as e:
                return 429, {"error": "token_cap", "detail": str(e), "usage": s.as_dict()}
            pt = ct = mp = mc = 0
            # prompt tokens: the metered count, or a third of the UTF-8 bytes if larger (a tokenizer other than Qwen's)
            est = self.api.estimate(max(p_est, len(json.dumps(conv, ensure_ascii=False).encode()) // 3), mt)
            sid = s.text_sha and s.text_sha[:16]
            cost = 0.0
            try:
                t0 = time.time()
                signature = json.dumps([conv, think, mt, k], sort_keys=True)
                with s.lock:
                    occurrence = s.occurrences.get(signature, 0)
                    s.occurrences[signature] = occurrence + 1
                key = call_key(s.trajectory_id, signature, occurrence)
                r = self.ledger.execute(key, est, lambda: self.api.chat(conv, think, mt, logprobs=k))
                pt, ct, cost = r["prompt_tokens"], r["completion_tokens"], r["cost"]
                mp, mc = (p_est, self.count(r["thinking"] + r["text"])) if qwen else (pt, ct)
                if r["finish_reason"] == "refusal":
                    with s.lock:
                        s.api_failures += 1
                rec = {"session": sid, "t": round(time.time() - t0, 2), "think": think, "max_tokens": mt,
                       "prompt_tokens": pt, "completion_tokens": ct, "finish": r["finish_reason"], "cost": cost}
                if qwen:
                    rec["qwen_prompt_tokens"] = p_est
                if "cache_hit_tokens" in r:  # DeepSeek: the prompt tokens billed at the cache-hit price
                    rec["cache_hit_tokens"] = r["cache_hit_tokens"]
                if k:  # a scoring call: its one-word answer and how many top logprobs came back
                    rec.update(answer=r["text"][:8], n_top=len((r.get("logprobs") or [{}])[0]))
                self._log(rec)
            except SpendCapReached as e:
                with s.lock:
                    s.api_failures += 1
                    s.cap_refusals += 1
                self._log({"session": sid, "error": "budget", "detail": str(e)})
                return 503, {"error": "budget", "detail": str(e)}
            except ProviderRejected as e:   # definite 4xx, not billed: the monitor sees it, as with the 9B's errors
                with s.lock:
                    s.api_failures += 1
                self._log({"session": sid, "error": "api", "detail": str(e)})
                return 502, {"error": "api", "detail": str(e)}
            except Exception as e:   # unavailable after retries / outcome unknown: the part is relaunched
                with s.lock:
                    s.api_failures += 1
                    s.infra_failures += 1
                # our own messages only (UncertainCall / ProviderUnavailable texts carry no request, header or key)
                detail = str(e)[:300] if isinstance(e, (UncertainCall, ProviderUnavailable)) else type(e).__name__
                self._log({"session": sid, "error": "unavailable", "detail": detail})
                return 503, {"error": "unavailable", "detail": detail}
            finally:
                s.settle(reserved, mp, mc)
            res = {f: r[f] for f in ("text", "thinking", "finish_reason")}
            res["usage"] = {"prompt_tokens": mp, "completion_tokens": mc}
            if k:
                res["logprobs"] = r.get("logprobs") or []
            results.append(res)
        return 200, {"results": results}

    def session_summary(self, s: Session):
        """One line per finished trajectory (keyed by transcript sha256) for api_shard.py's failure accounting."""
        if self.a.session_log:
            with self.log_lock, open(self.a.session_log, "a") as f:
                f.write(json.dumps(s.as_dict()) + "\n")

    def _log(self, rec: dict):
        if self.log:
            with self.log_lock:
                self.log.write(json.dumps(rec) + "\n")
                self.log.flush()


class UnixHTTPServer(socketserver.ThreadingMixIn, HTTPServer):
    address_family = socket.AF_UNIX
    daemon_threads = True

    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = "amr", 0


def handler(srv: Server, admin: bool):
    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def _send(self, code: int, obj):
            b = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def _body(self) -> dict:
            n = int(self.headers.get("Content-Length") or 0)
            return json.loads(self.rfile.read(n) or b"{}") if n else {}

        def _session(self):
            s = srv.sessions.get(self.headers.get("X-AMR-Session", ""))
            if s is None:
                self._send(403, {"error": "unknown session"})
            return s

        def do_GET(self):
            self._body()  # drain any body (the runner's admin client sends "{}"), or it poisons the connection
            path = self.path.split("?")[0]
            if path == "/health":
                return self._send(200, {"ok": True})
            if admin and path == "/admin/sessions":
                return self._send(200, {k[:8]: v.as_dict() for k, v in srv.sessions.items()})
            if not admin and path == "/v1/info":
                return self._send(200, srv.info())
            if not admin and path == "/v1/usage":
                s = self._session()
                return s and self._send(200, s.as_dict())
            self._send(404, {"error": "not found"})

        def do_POST(self):
            path = self.path.split("?")[0]
            body = self._body()
            if admin and path == "/admin/sessions":
                return self._send(200, srv.create(body))
            if not admin and path == "/v1/chat":
                s = self._session()
                if s:
                    self._send(*srv.chat(s, body))
                return
            if not admin and path in ("/v1/generate", "/v1/forward", "/v1/hf_generate"):
                return self._send(400, {"error": f"{path} is not available with an API model; use chat()"})
            self._send(404, {"error": "not found"})

        def do_DELETE(self):
            self._body()
            if admin and self.path.startswith("/admin/sessions/"):
                s = srv.sessions.pop(self.path.rsplit("/", 1)[1], None)
                if s:
                    srv.session_summary(s)
                return self._send(200 if s else 404, s.as_dict() if s else {"error": "unknown session"})
            self._send(404, {"error": "not found"})
    return H


def serve(path: str, h, mode: int) -> UnixHTTPServer:
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass
    httpd = UnixHTTPServer(path, h)
    os.chmod(path, mode)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--socket", required=True)
    ap.add_argument("--admin-socket", required=True)
    ap.add_argument("--provider", choices=["deepseek", "fake"], required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--key-file", default=None)
    ap.add_argument("--key-keychain", default=None, help="macOS keychain service name holding the key (instead of a file)")
    ap.add_argument("--ledger-dir", required=True)
    ap.add_argument("--ledger-id", required=True)
    ap.add_argument("--budget", type=float, required=True)
    ap.add_argument("--qwen-tokenizer", default="/path/to/amr/models/Qwen3.5-9B/tokenizer.json")
    ap.add_argument("--context", type=int, default=262144, help="reported as max_model_len (planning only)")
    ap.add_argument("--effort", default=None)
    ap.add_argument("--tpm", type=float, default=800_000, help="anthropic: input tokens per minute this process may send")
    ap.add_argument("--base-url", default="https://api.deepseek.com/v1")
    ap.add_argument("--extra-body", default=None, help="JSON merged into every DeepSeek request body")
    ap.add_argument("--prices-json", default=None, help='PEAK CNY per 1M tokens {"miss","hit","out"} (api_provider)')
    ap.add_argument("--peak-rule", choices=["beijing", "flat"], default="beijing")
    ap.add_argument("--meter", choices=["api", "qwen"], default="api",
                    help="session token accounting: the API's counts, or the 9B server's (Qwen tokenizer + template)")
    ap.add_argument("--max-top-logprobs", type=int, default=20, help="DeepSeek: top_logprobs is clipped to this")
    ap.add_argument("--call-log", default=None)
    ap.add_argument("--session-log", default=None, help="per finished session: usage + api_failures + transcript sha")
    ap.add_argument("--n-records", type=int, default=0)
    ap.add_argument("--fake-price", type=float, default=0)
    a = ap.parse_args(argv)
    srv = Server(a)
    serve(a.socket, handler(srv, admin=False), 0o777)  # the monitors' containers run as the same uid; 0777 as amr_model
    serve(a.admin_socket, handler(srv, admin=True), 0o700)
    print(f"[api_server] ready on {a.socket} ({a.provider}:{a.model}, budget {a.budget})", file=sys.stderr, flush=True)
    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    stop.wait()


if __name__ == "__main__":
    main()
