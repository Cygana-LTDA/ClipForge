"""The pixel-art studio: what its own command `comandos/acervo.py json` says it has."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from ..contract import OWN_WORK, item
from . import Export, channel, tags

MODULE = "pixelstudio"
KIND = {"personagem": "character", "lugar": "place", "objeto": "object", "acao": "action", "efeito": "effect",
        "som": "sound", "musica": "track"}
HEARD = ("som", "musica")
SECONDS = 60


def inputs(root: Path) -> list[Path]:
    return [root / "pixelstudio/comandos/acervo.py", *sorted((root / "pixelstudio/acervo").rglob("*.py"))]


def _cards(root: Path) -> list[dict]:
    """In a process of its own: the studio puts `estudio`, `motor` and `gente` on the import path as loose names."""
    with tempfile.TemporaryDirectory(prefix="clipforge-library-") as folder:
        out = Path(folder) / "acervo.json"
        done = subprocess.run([sys.executable, "comandos/acervo.py", "json", str(out)], cwd=root / "pixelstudio",
                              env={**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"},
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", timeout=SECONDS)
        if done.returncode:
            raise RuntimeError(f"acervo.py json falhou: {(done.stderr or done.stdout).strip()[-400:]}")
        data = json.loads(out.read_text(encoding="utf-8"))
    if data.get("versao") != 1:
        raise RuntimeError(f"acervo.py json está na versão {data.get('versao')!r}; aqui se lê a 1")
    return data["itens"]


def _music(d: dict) -> tuple[list[str], list[str]]:
    """(tags, sentences) that let someone who cannot listen choose a piece: what the studio's card describes and measures."""
    if "descricao" not in d:
        return [], []
    said, measured = d["descricao"], d["medido"]
    slow, fast = measured["bpm"]
    return [*said["genero"], *said["clima"], *measured["instrumentos"]], [
        f"energia {said['energia']['nivel']}: {said['energia']['muda']}", f"{measured['tom']}, {slow} a {fast} batidas por minuto",
        f"serve para: {', '.join(said['serve_para'])}",       # not `evita`: a search for «romântica» would find what is not
        f"descrita pela partitura, sem ouvir; ficha inteira: pixelstudio/comandos/acervo.py ficha {d['id']}"]


def card(d: dict) -> dict:
    owners = d["canal"] if isinstance(d["canal"], list) else [d["canal"]]
    channels = list(dict.fromkeys(map(channel, owners)))
    actions = d.get("acoes") if isinstance(d.get("acoes"), list) else []
    # `owner` is one channel: something shared by two of them is known, but has no single answer
    heard = d["tipo"] in HEARD
    told, music = _music(d)
    summary = "; ".join(filter(None, (d["resumo"], d.get("cena") and f"cena: {d['cena']}", *music, d.get("direitos"))))
    said = d.get("aprovacao")
    return item(MODULE, KIND[d["tipo"]], d["id"], d.get("nome") or d["id"].replace("_", " "), summary=summary,
                tags=tags(*(o for o in owners if o != "livre"), *actions, *told, *(v.replace("_", " ") for v in d.get("variantes", ()) if not v.isdigit())),
                style="som por código" if heard else "pixel art",
                owner=channels[0] if len(channels) == 1 else "", license=OWN_WORK, source=f"pixelstudio/{d['arquivo']}",
                approval={"words": said["palavras"], "date": said["data"], "where": said["onde"]} if said else None)


def export(root: Path) -> Export:
    return Export([card(d) for d in _cards(root)])
