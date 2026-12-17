"""Presence/hash check and the explicit download of the catalog's files.

`python -m scene3d.library fetch` only checks; `--download` fetches what is missing. Nothing else
in scene3d downloads: validation, the render-input builder and the render only read local files
and refuse when one is missing or differs (docs/modulo-cenario-3d.md, section 4, like
`matte.py --download`).

Safety rules of the download:
- only files the catalog lists, from its https URL (catalog.DOWNLOAD_HOSTS);
- written to `<file>.part` next to the target, hashed while streaming, size bounded by the
  catalog's byte count; promoted with os.replace only when size and SHA-256 match;
- a mismatch or an error deletes the `.part` and is reported; the target is never left half
  written;
- an existing file whose hash differs is NOT overwritten: it may be a file the user changed on
  purpose, so the command stops and says which file to remove by hand.
"""
from __future__ import annotations

import hashlib
import os
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .catalog import Asset, AssetFile, Library

CHUNK = 1 << 20
USER_AGENT = "ClipForge-scene3d-library/1"
TIMEOUT_S = 60


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(CHUNK), b""):
            h.update(block)
    return h.hexdigest()


@dataclass
class FileStatus:
    asset: str
    file: AssetFile
    path: Path
    status: str              # ok | missing | mismatch | downloaded | failed
    detail: str = ""


def check_file(asset: Asset, f: AssetFile, root: Path) -> FileStatus:
    path = root / Path(*f.path.split("/"))
    if not path.is_file():
        return FileStatus(asset.id, f, path, "missing", "arquivo ausente")
    size = path.stat().st_size
    if size != f.bytes:
        return FileStatus(asset.id, f, path, "mismatch", f"tamanho {size} != {f.bytes} do catálogo")
    digest = sha256_file(path)
    if digest != f.sha256:
        return FileStatus(asset.id, f, path, "mismatch", f"SHA-256 {digest} != {f.sha256} do catálogo")
    return FileStatus(asset.id, f, path, "ok")


def _download(f: AssetFile, path: Path, url: str, opener: Callable) -> tuple[bool, str]:
    part = path.with_name(path.name + ".part")
    path.parent.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256()
    n = 0
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with opener(req, timeout=TIMEOUT_S) as resp, open(part, "wb") as out:
            for block in iter(lambda: resp.read(CHUNK), b""):
                n += len(block)
                if n > f.bytes:
                    raise ValueError(f"o servidor mandou mais que os {f.bytes} bytes do catálogo")
                h.update(block)
                out.write(block)
        if n != f.bytes:
            raise ValueError(f"recebidos {n} bytes, o catálogo diz {f.bytes}")
        if h.hexdigest() != f.sha256:
            raise ValueError(f"SHA-256 {h.hexdigest()} != {f.sha256} do catálogo; arquivo recusado")
        os.replace(part, path)
        return True, ""
    except BaseException as e:          # includes KeyboardInterrupt: never leave a .part behind
        try:
            part.unlink()
        except FileNotFoundError:
            pass
        if not isinstance(e, Exception):
            raise
        return False, str(e)


def fetch(library: Library, root: Path, *, download: bool = False, only: set | None = None,
          url_for: Callable[[AssetFile], str] | None = None,
          opener: Callable | None = None, log: Callable[[str], None] = lambda s: None) -> list[FileStatus]:
    """Check every file of the catalog (or of the assets in `only`) under `root`; with
    download=True fetch the missing ones. `url_for` and `opener` exist for the tests (a local
    fake server); the command line always uses the catalog URL."""
    opener = opener or urllib.request.urlopen       # looked up at call time (tests forbid the network)
    out = []
    for asset in library.assets.values():
        if only and asset.id not in only:
            continue
        for f in asset.files:
            st = check_file(asset, f, root)
            if st.status == "missing" and download:
                url = url_for(f) if url_for else f.url
                log(f"baixando {asset.id}: {f.path} ({f.bytes} bytes) de {url}")
                ok, why = _download(f, st.path, url, opener)
                st = FileStatus(asset.id, f, st.path, "downloaded" if ok else "failed", why)
            out.append(st)
    return out
