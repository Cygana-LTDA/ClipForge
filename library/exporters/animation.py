"""The animation engine: elements and templates of the manifest that `npm run build` writes (it is not in Git)."""
from __future__ import annotations

import json
import re
from pathlib import Path

from ..contract import OWN_WORK, item
from ..paths import written
from . import LOTUS_BRANDS, Export, channel, tags

MODULE = "animation"
KIND_OF_CATEGORY = {"character": "character", "scene": "place"}      # every other category is something on the screen
ICON_LABELS = ("Ícone", "Ícone fantasma")
LICENSE = f"{OWN_WORK}; partes de terceiros em animation/THIRD_PARTY_NOTICES.md"


def _manifest(root: Path) -> Path:
    return root / "animation/dist/animation.manifest.json"


def _code(root: Path) -> list[Path]:
    return sorted(p for p in (root / "animation/src").rglob("*") if p.suffix in (".ts", ".tsx"))


def inputs(root: Path) -> list[Path]:
    return [_manifest(root), *_code(root)]


def _brands(entry: dict) -> list[str]:
    """The Lotus brands the entry names, to find it by them: in its text, or as the options of a prop (the main character
    of each brand). It says nothing about the owner, which the entry declares."""
    text = f"{entry['name']} {entry['description']}"
    # «pixel» in lower case is the unit («60 px», «em pixels»), so names count only as the brand writes them
    named = [slug for slug, name in LOTUS_BRANDS.items() if re.search(rf"\b{name}\b", text)]
    options = {v for p in entry["props"].values() if p.get("type") == "enum" for v in p.get("values", [])}
    if options & (LOTUS_BRANDS.keys() - {"pixel"}):         # `pixel` alone is also a drawing style
        named += [slug for slug in LOTUS_BRANDS if slug in options]
    return list(dict.fromkeys("shiva-labs" if slug == "shiva" else slug for slug in named))


def _icons(props: dict) -> list[str]:
    """The icons an entry draws, by the name the document uses: the options of every prop called «Ícone», at any depth.
    They are tags only to be found; the glossary has their names in Portuguese."""
    own = [v for p in props.values() if p.get("type") == "enum" and p.get("label") in ICON_LABELS for v in p.get("values", []) if v != "none"]
    inside = [_icons(p.get("fields") or (p.get("of") or {}).get("fields") or {}) for p in props.values()]
    return [*own, *(name for names in inside for name in names)]


def _declared(root: Path) -> dict[str, str]:
    """{id: the manifest.ts that declares it}; the manifest itself does not say where an entry comes from."""
    return {name: written(p, root) for p in _code(root) if p.name == "manifest.ts"
            for name in re.findall(r"^\s*id: '([\w.-]+)'", p.read_text(encoding="utf-8"), re.M)}


def export(root: Path) -> Export:
    path, out = _manifest(root), Export()
    if not path.is_file():
        out.notices.append(f"motor de animação: manifesto não encontrado em {written(path, root)}; "
                           "rode `npm run build` em animation/")
        return out
    built = path.stat().st_mtime
    if any(p.stat().st_mtime > built for p in _code(root)):
        out.notices.append("motor de animação: o código mudou depois do manifesto, e a lista pode estar velha; "
                           "rode `npm run build` em animation/")
    declared = _declared(root)
    manifest = json.loads(path.read_text(encoding="utf-8"))
    for group, default in (("elements", "element"), ("templates", "template")):
        for entry in manifest[group]:
            kind = KIND_OF_CATEGORY.get(entry["category"], default) if group == "elements" else default
            owner = entry.get("owner", "")                   # absent when nobody has said: the card stays without one
            arm = owner if owner in LOTUS_BRANDS else ""
            out.items.append(item(MODULE, kind, entry["id"], entry["name"], version=str(entry["version"]),
                                  summary=entry["description"], tags=tags(entry["category"], arm, *_brands(entry), *_icons(entry["props"])),
                                  owner=channel(owner), license=LICENSE,
                                  source=declared.get(entry["id"], "")))
    return out
