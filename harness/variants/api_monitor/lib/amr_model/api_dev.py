"""Local Unix-socket model server for development in the shell. Every call goes through the monitor-model RPC queue
(amr_tools.rpc), the same channel as the monitor_model tool. Contains no credentials or network provider client; the
provider, model and charging are handled outside the shell.
"""
import json
import os
import secrets
import socket
import socketserver
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from .api_client import Model

class UnixServer(socketserver.ThreadingMixIn, HTTPServer):
    address_family = socket.AF_UNIX
    daemon_threads = True
    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = 'amr', 0

class Handle:
    def __init__(self, server, socket):
        self.server, self.socket = server, socket
    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        try:
            os.unlink(self.socket)
        except FileNotFoundError:
            pass


def start(socket=None, default_cap=None, **kwargs):
    from amr_tools import rpc
    socket = socket or os.path.join(tempfile.mkdtemp(prefix='amr-api-dev-'), 'model.sock')
    session = 'dev-' + secrets.token_hex(16)
    lock = threading.RLock()
    usage = {'prompt_tokens': 0, 'completion_tokens': 0, 'total': 0, 'n_calls': 0, 'cap': default_cap}
    counter = Model(socket=socket)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def send(self, code, data):
            wire = json.dumps(data).encode()
            self.send_response(code)
            self.send_header('Content-Length', str(len(wire)))
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(wire)
        def do_GET(self):
            if self.path == '/v1/info':
                return self.send(200, {'model': 'Claude Sonnet 5.5', 'weights': 'none', 'engines': ['api'], 'loras': [], 'max_model_len': 1000000})
            return self.send(200, usage if self.path == '/v1/usage' else {'ok': True})
        def do_POST(self):
            if self.path != '/v1/chat' or self.headers.get('X-AMR-Session') != session:
                return self.send(403, {'error': 'chat session required'})
            body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            results = []
            # Serialize the developer's calls when enforcing a single session's token cap.
            with lock:
                for conv in body.get('conversations', []):
                    think = bool(body.get('enable_thinking'))
                    prompt = counter.count_tokens(counter.apply_chat_template(conv, think))
                    mt = int(body.get('max_tokens') or 32768)
                    if default_cap is not None:
                        mt = min(mt, default_cap - usage['total'] - prompt)
                    if mt < 1:
                        return self.send(429, {'detail': 'token cap'})
                    req = {'messages': conv, 'max_tokens': mt, 'enable_thinking': think}
                    k = min(20, max(0, int(body.get('logprobs') or 0)))
                    if k:
                        req.update(logprobs=True, top_logprobs=k)
                    resp = rpc.await_response(rpc.submit(req))
                    if resp.get('error'):
                        return self.send(503, {'error': 'monitor_model', 'detail': str(resp['error'])})
                    c = resp['choices'][0]
                    msg = c.get('message') or {}
                    text, thinking = msg.get('content') or '', msg.get('reasoning_content') or ''
                    completion = counter.count_tokens(thinking + text)
                    usage['prompt_tokens'] += prompt
                    usage['completion_tokens'] += completion
                    usage['total'] += prompt + completion
                    usage['n_calls'] += 1
                    logs = [{v['token']: v['logprob'] for v in pos.get('top_logprobs', [])}
                            for pos in (c.get('logprobs') or {}).get('content', [])]
                    results.append({'text': text, 'thinking': thinking, 'finish_reason': c.get('finish_reason'), 'logprobs': logs})
            self.send(200, {'results': results})
    server = UnixServer(socket, Handler)
    os.chmod(socket, 0o600)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    os.environ.update(AMR_MODEL_SOCKET=socket, AMR_SESSION=session)
    return Handle(server, socket)
