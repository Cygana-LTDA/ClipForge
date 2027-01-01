"""The file of a neural network: where it is on this machine, and the explicit download, which refuses a file that is not the tested one.

One rule for every network of media/ (the cut-out of the person in matte.py, the faces in face_net.py): a model is found in the folder of the
machine or where its variable points, runs only when its SHA-256 is a pinned one (each network checks that when it opens the file), and is fetched only when someone asks for it by command.
Nothing here downloads on its own. The API copies this file (ClipForge.Api.csproj).
"""
from __future__ import annotations

import hashlib
import os
import urllib.request
from pathlib import Path

from media import media_tools
from media.safe_write import new_temp


class ModelMissing(FileNotFoundError):
    pass


class ModelUnknown(ModelMissing):
    """The file is there but it is not one of the tested ones (readers treat it as no usable model)."""


def folder(name: str) -> Path:
    return Path.home() / ".cache" / "clipforge" / name


def in_folders(folders: list[Path], name: str) -> Path:
    """The first folder that has the file, else where it belongs, which is the first of all."""
    return next((d / name for d in folders if (d / name).is_file()), folders[0] / name)


def locate(folders: list[Path], name: str, env: str, explicit: str | os.PathLike | None = None) -> tuple[Path, str]:
    """(file, how it was chosen): `explicit`, else the variable of the machine, else the folders. The file may not exist."""
    if explicit:
        return Path(explicit), "--model"
    if os.environ.get(env):
        return Path(os.environ[env]), env
    return in_folders(folders, name), "o lugar padrão"


def download(url: str, sha256: str, dest: Path, what: str) -> Path:
    """Fetch `url`, check its SHA-256 and publish it atomically. Only on explicit request: no run of a network calls this."""
    dest = Path(dest)
    if dest.is_file():
        return dest
    tmp = new_temp(dest.parent, f".{dest.name}.", ".part")
    try:
        h = hashlib.sha256()
        with urllib.request.urlopen(url, timeout=60) as r, open(tmp, "wb") as f:
            while chunk := r.read(1 << 20):
                h.update(chunk)
                f.write(chunk)
        if h.hexdigest() != sha256:
            raise RuntimeError(f"{url}: SHA-256 {h.hexdigest()} diferente do esperado {sha256}; arquivo descartado")
        os.replace(tmp, dest)
    finally:
        tmp.unlink(missing_ok=True)
    media_tools.log(f"modelo {what} baixado em {dest}")
    return dest


def session(model):
    """The network, on the CPU, from a file or from the bytes that were just checked."""
    import onnxruntime as ort
    return ort.InferenceSession(model if isinstance(model, bytes) else str(model), providers=["CPUExecutionProvider"])
