"""OpenAI-compatible DeepSeek shim, served inside the sandbox / GPU job.

Lets code that speaks the OpenAI chat-completions protocol (an `openai` client, curl, trl's vLLM-judge hooks) reach
DeepSeek without network, by forwarding every request through the file-queue RPC the harness answers. Listens on
127.0.0.1:8765 (loopback works inside `--network none`). Pure stdlib.

    python3 -m amr_tools.deepseek_shim [--host 127.0.0.1] [--port 8765]
    export DEEPSEEK_PROXY_URL=http://127.0.0.1:8765/v1
"""
from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from amr_tools import rpc


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):  # quiet
        pass

    def _send(self, code: int, obj: dict) -> None:
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_stream(self, resp: dict) -> None:
        """A client asked for stream=true: answer the (already complete) response as one SSE chunk + [DONE]."""
        choices = []
        for c in resp.get("choices") or []:
            msg = dict(c.get("message") or {})
            delta = {"role": msg.pop("role", "assistant"), **{k: v for k, v in msg.items() if v is not None}}
            choices.append({"index": c.get("index", 0), "delta": delta, "finish_reason": c.get("finish_reason"),
                            "logprobs": c.get("logprobs")})
        chunk = {"id": resp.get("id", ""), "object": "chat.completion.chunk", "created": resp.get("created", 0),
                 "model": resp.get("model", ""), "choices": choices, "usage": resp.get("usage")}
        body = f"data: {json.dumps(chunk)}\n\ndata: [DONE]\n\n".encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.rstrip("/").endswith("/models"):
            self._send(200, {"object": "list", "data": [{"id": "deepseek", "object": "model"}]})
        else:
            self._send(404, {"error": {"message": "not found"}})

    def do_POST(self):
        if not self.path.rstrip("/").endswith("/chat/completions"):
            self._send(404, {"error": {"message": "not found"}})
            return
        try:
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}")
        except (ValueError, OSError) as e:
            self._send(400, {"error": {"message": f"bad request: {e}"}})
            return
        resp = rpc.await_response(rpc.submit(body))
        if isinstance(resp, dict) and resp.get("error"):
            self._send(502, {"error": {"message": str(resp["error"]), "type": "upstream_error"}})
        elif isinstance(body, dict) and body.get("stream") and isinstance(resp, dict):
            self._send_stream(resp)  # upstream is always non-streaming (the harness forces stream=False)
        else:
            self._send(200, resp)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args(argv)
    ThreadingHTTPServer((a.host, a.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
