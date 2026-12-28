"""Manifesto local da base de voz (`voices/pt-BR/manifesto.json`): o que cada arquivo é e em que estado.

É um arquivo desta máquina, ao lado do áudio e ignorado pelo Git. A escrita é atômica, porque ele guarda
as revisões de texto que o usuário fez e não dá para refazê-las a partir do áudio.
"""
from __future__ import annotations

import hashlib
import json
import os
import secrets
from pathlib import Path

FORMAT = "clipforge.voice-base-manifest"
VERSION = 1
FILE_NAME = "manifesto.json"
TEXT_PENDING = "para-revisar"
TEXT_REVIEWED = "revisado"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for block in iter(lambda: source.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Sem tempfile: no Windows ele toma uma pasta sem permissão por nome em uso e tenta outros dois bilhões. Aqui a recusa é o erro.
    temporary = path.with_name(f".{path.name}.{os.getpid()}-{secrets.token_hex(4)}.tmp")
    try:
        with open(temporary, "x", encoding="utf-8") as target:
            json.dump(value, target, ensure_ascii=False, indent=2)
            target.write("\n")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def load(base: Path) -> dict:
    path = base / FILE_NAME
    if not path.exists():
        return {"format": FORMAT, "version": VERSION, "files": {}}
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict) or value.get("format") != FORMAT or value.get("version") != VERSION \
            or not isinstance(value.get("files"), dict):
        raise ValueError(f"Manifesto de versão ou formato desconhecido: {path}")
    return value


def save(base: Path, value: dict) -> None:
    write_json(base / FILE_NAME, value)


def text_status(entry: dict, text: str | None) -> str | None:
    """Revisado só enquanto o texto é exatamente o que o usuário revisou."""
    if text is None:
        return None
    review = entry.get("review")
    return TEXT_REVIEWED if review and review.get("textSha256") == sha256_text(text) else TEXT_PENDING
