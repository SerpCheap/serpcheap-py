import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_HERE, "..", "src"))


class _Recorder:
    def __init__(self):
        self.method = None
        self.path = None
        self.headers = {}
        self.body = None
        self.hits = 0


def make_handler(recorder, responder):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _handle(self):
            recorder.hits += 1
            length = int(self.headers.get("content-length", 0))
            raw = self.rfile.read(length) if length else b""
            recorder.method = self.command
            recorder.path = self.path
            recorder.headers = {k.lower(): v for k, v in self.headers.items()}
            recorder.body = raw
            status, body, extra_headers = responder(recorder, raw)
            self.send_response(status)
            for k, v in (extra_headers or {}).items():
                self.send_header(k, v)
            self.send_header("content-type", "application/json")
            payload = body if isinstance(body, (bytes, bytearray)) else body.encode("utf-8")
            self.send_header("content-length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_POST(self):
            self._handle()

        def do_GET(self):
            self._handle()

    return Handler


class Server:
    def __init__(self, responder):
        self.recorder = _Recorder()
        handler = make_handler(self.recorder, responder)
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=5)

    @property
    def base_url(self):
        host, port = self.httpd.server_address
        return f"http://{host}:{port}"


def json_body(obj):
    return json.dumps(obj)


def ok_responder(body):
    def responder(recorder, raw):
        return 200, json_body(body), None

    return responder
