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
    # an hdri: fetch does not care about the kind, and a material would need a .blend or its maps
    files = [{"path": f"test/a/{name}", "role": "environment", "url": f"https://dl.polyhaven.org/file/ph-assets/test/{name}",
              "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()} for name, data in payloads.items()]
    return parse_library({"schema": "clipforge.scene3d-library", "version": 1, "assets": [
        {"id": "a", "kind": "hdri", "title": "A", "license": {"id": "CC0-1.0", "url": "https://polyhaven.com/license"},
         "source": {"name": "Fixture", "page": "https://polyhaven.com/a/a"}, "authors": ["X"],
         "files": files, "budget": {"texture2k": 0, "triangles": 0}}]})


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


# ---------------------------------------------------------------- ambientCG: maps inside a zip

COLOR = b"mapa de cor do material " * 50
ROUGH = b"mapa de rugosidade " * 60


def _zip(members: dict[str, bytes]) -> bytes:
    import io
    import zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in members.items():
            z.writestr(name, data)
    return buf.getvalue()


def _zip_catalog(zdata: bytes, maps: dict[str, bytes]):
    files = [{"path": f"ambientcg/M/1k/{name}", "role": "texture", "map": m,
              "url": "https://ambientcg.com/get?file=M_1K-JPG.zip", "bytes": len(data),
              "sha256": hashlib.sha256(data).hexdigest(),
              "archive": {"member": name, "bytes": len(zdata), "sha256": hashlib.sha256(zdata).hexdigest()}}
             for m, (name, data) in maps.items()]
    return parse_library({"schema": "clipforge.scene3d-library", "version": 1, "assets": [
        {"id": "m", "kind": "material", "title": "M", "license": {"id": "CC0-1.0", "url": "https://docs.ambientcg.com/license/"},
         "source": {"name": "ambientCG", "page": "https://ambientcg.com/a/M"}, "authors": ["X"],
         "files": files, "tile": 1.0, "budget": {"texture2k": 0, "triangles": 0}}]})


def test_archive_downloads_once_and_extracts_only_the_members(tmp_path, server):
    served, hits, url_for = server
    zdata = _zip({"M_Color.jpg": COLOR, "M_Roughness.jpg": ROUGH, "../fora.txt": b"nunca extraido"})
    served["pack.zip"] = zdata
    lib = _zip_catalog(zdata, {"color": ("M_Color.jpg", COLOR), "roughness": ("M_Roughness.jpg", ROUGH)})
    zip_url = lambda f: url_for(type("F", (), {"path": "pack.zip"})())
    res = fetch(lib, tmp_path, download=True, url_for=zip_url, opener=LOCAL)
    assert [s.status for s in res] == ["downloaded", "downloaded"]
    assert hits == ["pack.zip"]                       # one download for both maps
    assert (tmp_path / "ambientcg/M/1k/M_Color.jpg").read_bytes() == COLOR
    assert (tmp_path / "ambientcg/M/1k/M_Roughness.jpg").read_bytes() == ROUGH
    # the zip is only a vehicle and the hostile member is never written
    assert sorted(p.name for p in tmp_path.rglob("*") if p.is_file()) == ["M_Color.jpg", "M_Roughness.jpg"]


def test_archive_with_other_member_content_is_refused(tmp_path, server):
    served, _, url_for = server
    zdata = _zip({"M_Color.jpg": b"x" * len(COLOR)})      # same size, other bytes
    served["pack.zip"] = zdata
    lib = _zip_catalog(zdata, {"color": ("M_Color.jpg", COLOR)})
    res = fetch(lib, tmp_path, download=True, url_for=lambda f: url_for(type("F", (), {"path": "pack.zip"})()),
                opener=LOCAL)
    assert res[0].status == "failed" and "SHA-256" in res[0].detail
    assert not any(p.is_file() for p in tmp_path.rglob("*"))


def test_archive_itself_is_checked(tmp_path, server):
    served, _, url_for = server
    zdata = _zip({"M_Color.jpg": COLOR})
    served["pack.zip"] = _zip({"M_Color.jpg": COLOR, "extra.txt": b"x"})   # another zip
    lib = _zip_catalog(zdata, {"color": ("M_Color.jpg", COLOR)})
    res = fetch(lib, tmp_path, download=True, url_for=lambda f: url_for(type("F", (), {"path": "pack.zip"})()),
                opener=LOCAL)
    assert res[0].status == "failed"
    assert not any(p.is_file() for p in tmp_path.rglob("*"))


# ---------------------------------------------------------------- Sketchfab: files put in place by hand

GLB = b"glb do balcao de teste " * 80


def _manual_catalog(data: bytes, archive: dict | None = None):
    f = {"path": "sketchfab/b/1k/balcao.glb", "role": "gltf",
         "url": "https://sketchfab.com/3d-models/balcao-0123456789abcdef", "bytes": len(data),
         "sha256": hashlib.sha256(data).hexdigest(), "manual": True}
    if archive:
        f["archive"] = archive
    return parse_library({"schema": "clipforge.scene3d-library", "version": 1, "assets": [
        {"id": "b", "kind": "model", "title": "B", "license": {"id": "CC-BY-4.0", "url": "https://creativecommons.org/licenses/by/4.0/"},
         "source": {"name": "Sketchfab", "page": "https://sketchfab.com/3d-models/balcao-0123456789abcdef"},
         "authors": ["X"], "resolution": "1k", "files": [f], "scale": 1.0, "size": [2.0, 0.6, 1.0],
         "budget": {"texture2k": 0, "triangles": 0}, "attribution": {"title": "B", "author": "X"}}]})


def test_manual_file_is_never_downloaded_and_says_where_to_put_it(tmp_path, server):
    """Item 16 of docs/pendencias.md: Sketchfab needs the user's login, so even --download only
    tells what to download and where; nothing is requested."""
    served, hits, url_for = server
    served["balcao.glb"] = GLB
    lib = _manual_catalog(GLB)
    for download in (False, True):
        res = fetch(lib, tmp_path, download=download, url_for=url_for, opener=LOCAL)
        assert [s.status for s in res] == ["manual"]
        hint = res[0].detail
        assert "https://sketchfab.com/3d-models/balcao-0123456789abcdef" in hint and ".glb" in hint
        assert "texturas em 1k" in hint and str(tmp_path / "sketchfab/b/1k/balcao.glb") in hint
    assert hits == [] and not any(tmp_path.rglob("*"))


def test_manual_file_put_by_hand_is_checked_like_any_other(tmp_path):
    lib = _manual_catalog(GLB)
    target = tmp_path / "sketchfab/b/1k/balcao.glb"
    target.parent.mkdir(parents=True)
    target.write_bytes(GLB)
    assert [s.status for s in fetch(lib, tmp_path, download=True)] == ["ok"]
    target.write_bytes(GLB[:-1] + b"!")               # same size, other bytes: refused, never touched
    res = fetch(lib, tmp_path, download=True)
    assert res[0].status == "mismatch" and "SHA-256" in res[0].detail
    assert target.read_bytes() != GLB


def test_manual_zip_names_the_member_to_extract(tmp_path):
    lib = _manual_catalog(GLB, {"member": "source/balcao.glb", "bytes": 1234, "sha256": "a" * 64})
    hint = fetch(lib, tmp_path)[0].detail
    assert "o .zip" in hint and "extraia só source/balcao.glb" in hint and "1234 bytes" in hint


def test_cli_explains_manual_files(tmp_path, capsys):
    code = cli.main(["fetch", "--root", str(tmp_path), "--asset", "reception_desk_01", "--download"])
    out = capsys.readouterr().out
    assert code == 1
    assert "À MÃO" in out and "https://sketchfab.com/3d-models/reception-desk-01-" in out
    assert "nunca baixa este arquivo" in out and not any(tmp_path.rglob("*"))


def test_archive_member_in_a_folder_is_extracted_to_the_catalog_path(tmp_path, server):
    """A zip member may carry folders (Sketchfab's source/); the file still lands only at the
    catalog path and the temporary zip is named after the member's file name."""
    served, hits, url_for = server
    zdata = _zip({"source/M_Color.jpg": COLOR})
    served["pack.zip"] = zdata
    lib = _zip_catalog(zdata, {"color": ("source/M_Color.jpg", COLOR)})
    res = fetch(lib, tmp_path, download=True, url_for=lambda f: url_for(type("F", (), {"path": "pack.zip"})()),
                opener=LOCAL)
    assert [s.status for s in res] == ["downloaded"]
    assert [p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*") if p.is_file()] == \
        ["ambientcg/M/1k/source/M_Color.jpg"]
