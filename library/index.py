"""Every card of every module, from a generated index outside Git.

The index only saves time: each module is exported again when a file it reads (exporter.inputs) changed, appeared or
went away. Deleting it loses nothing."""
from __future__ import annotations

import hashlib
import json
import os
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from . import contract, previews
from .exporters import ALL
from .paths import ROOT, is_url, resolve, written

ENV = "CLIPFORGE_LIBRARY_INDEX"
HERE = Path(__file__).resolve().parent


@dataclass
class Library:
    cards: list = field(default_factory=list)              # as exported, the wrong ones too: check() names them
    notices: list[str] = field(default_factory=list)       # what this machine lacks
    failures: list[str] = field(default_factory=list)      # modules that could not be read
    without: dict[str, str] = field(default_factory=dict)  # {card id: why it has no picture}, only what a run of `previews` said

    @property
    def items(self) -> list[dict]:
        """The valid cards, one per id."""
        return list({c["id"]: c for c in reversed(self.cards) if not contract.problems(c)}.values())[::-1]


def index_path(root: Path = ROOT) -> Path:
    """One per checkout: two worktrees may hold different catalogues."""
    chosen = os.environ.get(ENV, "").strip()
    key = hashlib.sha256(str(root).lower().encode()).hexdigest()[:8]
    return Path(chosen) if chosen else Path.home() / ".cache/clipforge/library" / f"index-{key}.json"


def _stamp(files: list[Path]) -> str:
    digest = hashlib.sha256()
    for path in [*files, *sorted(HERE.rglob("*.py"))]:                  # a new exporter reads the same files differently
        try:
            seen = path.stat()
            digest.update(f"{path}|{seen.st_mtime_ns}|{seen.st_size}\n".encode())
        except OSError:
            digest.update(f"{path}|-\n".encode())
    return digest.hexdigest()


def _saved(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data["modules"] if data["contractVersion"] == contract.VERSION else {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}                                           # absent, half written or of another version: made again


def load(root: Path = ROOT, exporters=ALL) -> Library:
    path, out = index_path(root), Library()
    saved, modules = _saved(path), {}
    for exporter in exporters:
        name = exporter.MODULE
        try:
            stamp = _stamp(exporter.inputs(root))
            entry = saved.get(name)
            if not entry or entry["stamp"] != stamp:
                made = exporter.export(root)
                entry = {"stamp": stamp, "items": made.items, "notices": made.notices}
        except Exception as error:                          # one broken catalogue must not hide the other modules
            out.failures.append(f"{name}: {type(error).__name__}: {error}")
            continue
        modules[name] = entry
        out.cards += entry["items"]
        out.notices += entry["notices"]
    if modules != saved:
        _write(path, modules)
    _illustrate(out, root)
    return out


def _illustrate(library: Library, root: Path) -> None:
    """The pictures made by `python -m library previews`. They stay out of the saved index, which keeps the cards as the
    modules export them."""
    pictures, library.without = previews.known(root)
    library.cards = [{**c, "preview": written(pictures[c["id"]], root)} if isinstance(c, dict) and c.get("id") in pictures else c
                     for c in library.cards]


def _write(path: Path, modules: dict) -> None:
    part = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        part.write_text(json.dumps({"contractVersion": contract.VERSION, "modules": modules}, ensure_ascii=False), encoding="utf-8")
        os.replace(part, path)
    except OSError:
        part.unlink(missing_ok=True)                        # without the index the answer is the same, only slower


def check(library: Library, root: Path = ROOT) -> dict[str, list[str]]:
    """{what is wrong: [where]}, only with what was found."""
    found: dict[str, list[str]] = {"módulo que não pôde ser lido": list(library.failures), "ficha fora do contrato": [],
                                   "id repetido": [], "sem licença": [], "caminho que não existe": []}
    for card in library.cards:
        wrong = contract.problems(card)
        if wrong:
            name = card.get("id") if isinstance(card, dict) else None
            found["ficha fora do contrato"].append(f"{name or 'sem id'}: {'; '.join(wrong)}")
            continue
        if not card["license"].strip():
            found["sem licença"].append(card["id"])
        for f in ("source", "preview"):
            if card[f] and not is_url(card[f]) and not resolve(card[f], root).exists():
                found["caminho que não existe"].append(f"{card['id']}: {f} {card[f]}")
    ids = Counter(c["id"] for c in library.cards if isinstance(c, dict) and isinstance(c.get("id"), str))
    found["id repetido"] = [f"{i} ({n} vezes)" for i, n in ids.items() if n > 1]
    return {k: v for k, v in found.items() if v}
