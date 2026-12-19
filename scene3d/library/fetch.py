"""Presence/hash check and the explicit download of the catalog's files.

`python -m scene3d.library fetch` only checks; `--download` fetches what is missing. Nothing else
in scene3d downloads: validation, the render-input builder and the render only read local files
and refuse when one is missing or differs (docs/index.html#cenario-3d-regras, like
`matte.py --download`).

Safety rules of the download:
- only files the catalog lists, from its https URL (catalog.DOWNLOAD_HOSTS);
- written to `<file>.part` next to the target, hashed while streaming, size bounded by the
  catalog's byte count; promoted with os.replace only when size and SHA-256 match;
- a mismatch or an error deletes the `.part` and is reported; the target is never left half
  written;
- an existing file whose hash differs is NOT overwritten: it may be a file the user changed on
  purpose, so the command stops and says which file to remove by hand;
- a file extracted from a zip (catalog `archive`, ambientCG) downloads the zip once per run under
  the same bounds (its size and SHA-256 are in the catalog), reads only the named member, checks
  the member's own size and SHA-256 and deletes the zip at the end.

Manual files (catalog `manual`, Sketchfab; docs/index.html#cenario-3d-catalogo): the source gives
the file only to a logged-in account, through a link that expires, so the command never downloads
it, with or without --download. The user downloads it on the model page and puts it at its path;
fetch then checks it like any other file (size and SHA-256, never overwritten). A missing one is
reported as `manual`, with what to download and where to put it (`manual_hint`).
"""
from __future__ import annotations

import hashlib
import os
import urllib.request
import zipfile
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
    status: str              # ok | missing | mismatch | downloaded | failed | manual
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


def manual_hint(asset: Asset, f: AssetFile, path: Path) -> str:
    """How to put a manual file in place: the page, the format and resolution to pick there, the
    zip member when the download is a zip, and the exact target path."""
    fmt = "o .zip" if f.archive else ("glTF binário (.glb)" if path.suffix.lower() == ".glb" else f"o {path.suffix}")
    res = f", texturas em {asset.resolution}" if asset.resolution else ""
    what = (f"; do zip ({f.archive.bytes} bytes), extraia só {f.archive.member}" if f.archive else "")
    return (f"baixe à mão, com o login da conta, em {f.url} ({fmt}{res}){what} e ponha em {path} "
            f"({f.bytes} bytes); o fetch confere o SHA-256 e nunca baixa este arquivo")


def _stream(url: str, part: Path, size: int, sha256: str, opener: Callable) -> None:
    """Writes `url` to `part`, refusing more bytes than `size` and a different SHA-256 (raises)."""
    h = hashlib.sha256()
    n = 0
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with opener(req, timeout=TIMEOUT_S) as resp, open(part, "wb") as out:
        for block in iter(lambda: resp.read(CHUNK), b""):
            n += len(block)
            if n > size:
                raise ValueError(f"o servidor mandou mais que os {size} bytes do catálogo")
            h.update(block)
            out.write(block)
    if n != size:
        raise ValueError(f"recebidos {n} bytes, o catálogo diz {size}")
    if h.hexdigest() != sha256:
        raise ValueError(f"SHA-256 {h.hexdigest()} != {sha256} do catálogo; arquivo recusado")


def _unlink(p: Path) -> None:
    try:
        p.unlink()
    except FileNotFoundError:
        pass


def _extract(f: AssetFile, zip_path: Path, part: Path) -> None:
    """Copies the catalog member of a checked zip to `part`, bounded by the catalog's byte count
    and checked by its SHA-256. Only the named member is read (never extractall), so a hostile
    name inside the zip cannot write outside the target folder."""
    with zipfile.ZipFile(zip_path) as z:
        try:
            info = z.getinfo(f.archive.member)
        except KeyError:
            raise ValueError(f"o zip não tem {f.archive.member}") from None
        if info.file_size != f.bytes:
            raise ValueError(f"{f.archive.member} tem {info.file_size} bytes no zip, o catálogo diz {f.bytes}")
        h = hashlib.sha256()
        with z.open(info) as src, open(part, "wb") as out:
            for block in iter(lambda: src.read(CHUNK), b""):
                h.update(block)
                out.write(block)
    if h.hexdigest() != f.sha256:
        raise ValueError(f"SHA-256 {h.hexdigest()} != {f.sha256} do catálogo; arquivo recusado")


def _download(f: AssetFile, path: Path, url: str, opener: Callable, zips: dict) -> tuple[bool, str]:
    """Fetches one missing file; `zips` keeps each checked archive of this run ({url: path}), so
    the maps of one ambientCG material download their zip once."""
    part = path.with_name(path.name + ".part")
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        if f.archive is None:
            _stream(url, part, f.bytes, f.sha256, opener)
        else:
            if url not in zips:
                # the member may carry folders (catalog.py): only its name names the temporary zip
                zpart = path.with_name(f.archive.member.rsplit("/", 1)[-1] + ".zip.part")
                try:
                    _stream(url, zpart, f.archive.bytes, f.archive.sha256, opener)
                except BaseException:
                    _unlink(zpart)
                    raise
                zips[url] = zpart
            _extract(f, zips[url], part)
        os.replace(part, path)
        return True, ""
    except BaseException as e:          # includes KeyboardInterrupt: never leave a .part behind
        _unlink(part)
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
    zips: dict = {}
    try:
        for asset in library.assets.values():
            if only and asset.id not in only:
                continue
            for f in asset.files:
                st = check_file(asset, f, root)
                if st.status == "missing" and f.manual:
                    # never downloaded, --download or not: the page needs the user's login
                    st = FileStatus(asset.id, f, st.path, "manual", manual_hint(asset, f, st.path))
                elif st.status == "missing" and download:
                    url = url_for(f) if url_for else f.url
                    what = f" (de {f.archive.member} no zip)" if f.archive else ""
                    log(f"baixando {asset.id}: {f.path} ({f.bytes} bytes) de {url}{what}")
                    ok, why = _download(f, st.path, url, opener, zips)
                    st = FileStatus(asset.id, f, st.path, "downloaded" if ok else "failed", why)
                out.append(st)
    finally:
        for z in zips.values():         # the zips are only a vehicle: the catalog keeps the files
            _unlink(z)
    return out
