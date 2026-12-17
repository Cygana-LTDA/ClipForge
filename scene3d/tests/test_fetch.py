"""The explicit fetch command against a local fake server (never the real Poly Haven)."""
import hashlib
import http.server
import threading
import urllib.request

import pytest

from scene3d.library import __main__ as cli
from scene3d.library.catalog import parse_library
from scene3d.library.fetch import fetch

GOOD = b"conteudo do asset de teste " * 100
OTHER = b"outro conteudo com o mesmo tamanho!!" * 75


def _catalog(payloads: dict[str, bytes]):
    files = [{"path": f"test/a/{name}", "role": "texture", "url": f"https://dl.polyhaven.org/file/ph-assets/test/{name}",
              "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()} for name, data in payloads.items()]
    return parse_library({"schema": "clipforge.scene3d-library", "version": 1, "assets": [
        {"id": "a", "kind": "material", "title": "A", "license": {"id": "CC0-1.0", "url": "https://polyhaven.com/license"},
         "source": {"name": "Fixture", "page": "https://polyhaven.com/a/a"}, "authors": ["X"],
         "files": files, "tile": 2.0, "budget": {"texture2k": 0, "triangles": 0}}]})


@pytest.fixture()
def server():
    """Serves `served[name]` at /<name>; records every request."""
    served: dict[str, bytes] = {}
    hits: list[str] = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            name = self.path.rsplit("/", 1)[-1]
            hits.append(name)
            data = served.get(name)
            if data is None:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            pass

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    yield served, hits, (lambda f: f"{base}/{f.path.rsplit('/', 1)[-1]}")
    httpd.shutdown()
    httpd.server_close()


LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({})).open


def test_check_only_never_downloads(tmp_path, server):
    served, hits, url_for = server
    served["x.jpg"] = GOOD
    lib = _catalog({"x.jpg": GOOD})
    res = fetch(lib, tmp_path, url_for=url_for, opener=LOCAL)
    assert [s.status for s in res] == ["missing"]
    assert hits == [] and not any(tmp_path.rglob("*"))


def test_download_verifies_and_promotes(tmp_path, server):
    served, hits, url_for = server
    served["x.jpg"] = GOOD
    lib = _catalog({"x.jpg": GOOD})
    res = fetch(lib, tmp_path, download=True, url_for=url_for, opener=LOCAL)
    assert [s.status for s in res] == ["downloaded"]
    assert (tmp_path / "test/a/x.jpg").read_bytes() == GOOD
    assert not list(tmp_path.rglob("*.part"))
    # second run: present and verified, nothing requested again
    hits.clear()
    assert [s.status for s in fetch(lib, tmp_path, download=True, url_for=url_for, opener=LOCAL)] == ["ok"]
    assert hits == []


def test_wrong_content_refused_and_cleaned(tmp_path, server):
    served, _, url_for = server
    served["x.jpg"] = OTHER            # same size, other bytes
    assert len(OTHER) == len(GOOD)
    lib = _catalog({"x.jpg": GOOD})
    res = fetch(lib, tmp_path, download=True, url_for=url_for, opener=LOCAL)
    assert res[0].status == "failed" and "SHA-256" in res[0].detail
    assert not (tmp_path / "test/a/x.jpg").exists()
    assert not list(tmp_path.rglob("*.part"))


def test_oversized_response_refused(tmp_path, server):
    served, _, url_for = server
    served["x.jpg"] = GOOD + b"extra"
    lib = _catalog({"x.jpg": GOOD})
    res = fetch(lib, tmp_path, download=True, url_for=url_for, opener=LOCAL)
    assert res[0].status == "failed"
    assert not any(p.is_file() for p in tmp_path.rglob("*"))


def test_http_error_reported(tmp_path, server):
    _, _, url_for = server
    lib = _catalog({"x.jpg": GOOD})
    res = fetch(lib, tmp_path, download=True, url_for=url_for, opener=LOCAL)
    assert res[0].status == "failed" and "404" in res[0].detail


def test_existing_mismatch_is_never_overwritten(tmp_path, server):
    served, hits, url_for = server
    served["x.jpg"] = GOOD
    target = tmp_path / "test/a/x.jpg"
    target.parent.mkdir(parents=True)
    target.write_bytes(OTHER)
    lib = _catalog({"x.jpg": GOOD})
    res = fetch(lib, tmp_path, download=True, url_for=url_for, opener=LOCAL)
    assert res[0].status == "mismatch"
    assert target.read_bytes() == OTHER and hits == []


def test_cli_without_download_does_not_touch_network(tmp_path, capsys):
    """The command line checks only; urlopen is forbidden by conftest and would fail the test."""
    code = cli.main(["fetch", "--root", str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 1
    assert "AUSENTE" in out and "fetch --download" in out
    assert not any(tmp_path.rglob("*"))
