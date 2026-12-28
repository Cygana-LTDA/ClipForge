"""Shared pytest setup for the clipforge-animation-composer Skill: composer.py is a plain module in
scripts/ (not a package), so tests import it by putting that folder on sys.path."""
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


class FakeApi:
    """Records requests and answers from a dict keyed by (method, path-without-query)."""

    def __init__(self):
        self.routes = {}
        self.calls = []
        self.server = None

    def start(self):
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def _serve(self):
                length = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(length) if length else b""
                outer.calls.append((self.command, self.path, body))
                key = (self.command, self.path.split("?")[0])
                handler = outer.routes.get(key)
                if handler is None:
                    status, payload = 404, {"code": "animation.not_found", "error": "nada"}
                else:
                    status, payload = handler(self.path, body)
                data = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "image/png" if isinstance(payload, bytes) else "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_POST = _serve

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True).start()
        return f"http://127.0.0.1:{self.server.server_address[1]}"

    def stop(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def fake():
    api = FakeApi()
    api.base = api.start()
    yield api
    api.stop()
