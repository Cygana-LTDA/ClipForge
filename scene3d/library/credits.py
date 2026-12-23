"""Credits of the CC BY assets a piece shows: the text the user pastes in the post's description.

Decision of the user (19/12/2026, docs/index.html#cenario-3d-catalogo): CC BY assets may enter a
scene because their credit goes in the post's description. The catalog keeps the credit
(`attribution`, catalog.py); this module only gathers it for the assets a scene uses, in the order
they first appear, and writes `creditos.txt`. Three callers, one text:

- `python -m scene3d.library credits <document>`, before any render;
- the render command, next to its manifest (`<stem>.creditos.txt`, and `credits` in the manifest);
- the ad build, next to the delivery (`<delivery>.creditos.txt`), so N7 never leaves without it.

Publishing stays the user's: the file is ready to paste, nothing posts it. CC0 assets are not
listed (no credit required), so a piece made only of CC0 writes no file.
"""
from __future__ import annotations

import os
from pathlib import Path

from .catalog import Library

# CC BY 4.0 section 3(a)(1)(B) asks to say the material was modified: the scene scales, relights
# and re-materials it, so every entry says it was adapted.
ADAPTED = "adaptado para a cena 3D"
LICENSE_NAMES = {"CC-BY-4.0": "CC BY 4.0", "CC-BY-3.0": "CC BY 3.0"}


def credit_entries(library: Library, asset_ids) -> list[dict]:
    """One entry per CC BY asset among `asset_ids` (first appearance order, no repeats). An id the
    catalog does not know is an error: the caller validated the scene against this catalog."""
    out, seen = [], set()
    for aid in asset_ids:
        if aid in seen:
            continue
        seen.add(aid)
        asset = library.get(aid)
        if asset is None:
            raise ValueError(f"o catálogo não tem o asset {aid!r}")
        if not asset.needs_credit:
            continue
        entry = {"asset": aid, "title": asset.credit_title, "author": asset.credit_author,
                 "source": asset.source_page, "license": asset.license_id, "licenseUrl": asset.license_url}
        if asset.credit_author_page:
            entry["authorPage"] = asset.credit_author_page
        if asset.credit_notice:
            entry["notice"] = asset.credit_notice
        out.append(entry)
    return out


CREDIT_MESSAGE = ("asset com crédito obrigatório: em cena nova, use um CC0 ou um objeto próprio; em cena antiga ele vale, "
                  "com o crédito na descrição do post")


def credit_uses(scene) -> list[tuple[str, object, str, object]]:
    """[(JSON pointer, room or None, prop id or "", asset)] of the CC BY assets of a validated scene, each
    asset once per room, where it first appears; the environment of the look belongs to no room."""
    out = []
    look = scene.data["look"].get("environment")
    if look and scene.library.get(look).needs_credit:
        out.append(("/look/environment", None, "", scene.library.get(look)))
    for room in scene.rooms:
        seen = set()
        uses = [(f"/rooms/{room.index}/surfaces/{k}", "", a) for k, a in room.data.get("surfaces", {}).items()]
        for j, q in enumerate(room.data.get("props", [])):
            pid = q.get("id", q.get("asset", q.get("procedural")))
            uses += [(f"/rooms/{room.index}/props/{j}/{k}", pid, q[k]) for k in ("asset", "surface") if k in q]
        for path, pid, aid in uses:
            asset = scene.library.get(aid)
            if aid not in seen and asset is not None and asset.needs_credit:
                seen.add(aid)
                out.append((path, room, pid, asset))
    return out


def scene_asset_ids(scene) -> list[str]:
    """Catalog assets of a validated scene (scene3d.validate.document.ResolvedScene), room by room."""
    ids = []
    for room in scene.rooms:
        ids += [a for a in room.assets if a not in ids]
    return ids


def credits_text(entries: list[dict]) -> str:
    """The text for the post's description, in pt-BR, one line per asset (empty without entries)."""
    if not entries:
        return ""
    lines = ["Créditos dos modelos 3D (Creative Commons Atribuição):"]
    for e in entries:
        author = e["author"] + (f" ({e['authorPage']})" if e.get("authorPage") else "")
        name = LICENSE_NAMES.get(e["license"], e["license"])
        line = f"- «{e['title']}», de {author}, {e['source']}, licença {name} ({e['licenseUrl']}), {ADAPTED}."
        if e.get("notice"):
            line += f" {e['notice']}"
        lines.append(line)
    return "\n".join(lines) + "\n"


def write_credits(path: Path, entries: list[dict]) -> Path | None:
    """Writes `path` atomically (temp file + replace) when there is a credit; returns it, else None
    (the caller decides what to do with an older file of the same name)."""
    text = credits_text(entries)
    if not text:
        return None
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_text(text, encoding="utf-8", newline="\n")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    return path
