"""The sounds and the music made by code: what the audio module's own command `python -m audio json` says it has."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from ..contract import OWN_WORK, item
from . import Export, approved, one_owner, tags

MODULE = "audio"
CARDS = "pixelstudio"       # where the sounds were born: `pixelstudio/sound/...` is in the edit.json of videos already made
KIND = {"som": "sound", "musica": "track"}
SECONDS = 60


def inputs(root: Path) -> list[Path]:
    return [root / "audio/comandos/acervo.py", *sorted((root / "audio/acervo").rglob("*.py"))]


def _cards(root: Path) -> list[dict]:
    """In a process of its own: to read the cards is to open every sound file, and NumPy with them."""
    with tempfile.TemporaryDirectory(prefix="clipforge-library-") as folder:
        out = Path(folder) / "acervo.json"
        done = subprocess.run([sys.executable, "-m", "audio", "json", str(out)], cwd=root,
                              env={**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"},
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", timeout=SECONDS)
        if done.returncode:
            raise RuntimeError(f"python -m audio json falhou: {(done.stderr or done.stdout).strip()[-400:]}")
        data = json.loads(out.read_text(encoding="utf-8"))
    if data.get("versao") != 1:
        raise RuntimeError(f"python -m audio json está na versão {data.get('versao')!r}; aqui se lê a 1")
    return data["itens"]


def _music(d: dict) -> tuple[list[str], list[str]]:
    """(tags, sentences) that let someone who cannot listen choose a piece: what its card describes and measures."""
    if "descricao" not in d:
        return [], []
    said, measured = d["descricao"], d["medido"]
    slow, fast = measured["bpm"]
    return [*said["genero"], *said["clima"], *measured["instrumentos"]], [
        f"energia {said['energia']['nivel']}: {said['energia']['muda']}", f"{measured['tom']}, {slow} a {fast} batidas por minuto",
        f"serve para: {', '.join(said['serve_para'])}",       # not `evita`: a search for «romântica» would find what is not
        f"descrita pela partitura, sem ouvir; ficha inteira: python -m audio ficha {d['id']}"]


def card(d: dict) -> dict:
    owners = d["canal"] if isinstance(d["canal"], list) else [d["canal"]]
    told, music = _music(d)
    summary = "; ".join(filter(None, (d["resumo"], d.get("cena") and f"cena: {d['cena']}", *music, d.get("direitos"))))
    return item(CARDS, KIND[d["tipo"]], d["id"], d.get("nome") or d["id"].replace("_", " "), summary=summary,
                tags=tags(*(o for o in owners if o != "livre"), *told, *(v.replace("_", " ") for v in d.get("variantes", ()) if not v.isdigit())),
                style="som por código", owner=one_owner(owners), license=OWN_WORK, source=f"audio/{d['arquivo']}",
                approval=approved(d.get("aprovacao")))


def export(root: Path) -> Export:
    return Export([card(d) for d in _cards(root)])
