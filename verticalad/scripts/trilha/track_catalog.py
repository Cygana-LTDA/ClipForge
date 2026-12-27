"""What a track is, read from its licence note and from the catalog of Clips/_trilhas (clipforge.track-catalog v1).

The build (ad_sound.py), music.py and musicgen.py read it here. music.py mixes with the functions of ad_sound.py, so
ad_sound.py does not import music.py back.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import module_home  # noqa: E402

REPO = module_home.MODULE_DIR.parent
DEFAULT_DIR = REPO / "Clips" / "_trilhas"
CATALOG_NAME = "catalogo.json"
CATALOG_SCHEMA = "clipforge.track-catalog"
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".flac"}


def find_note(audio: Path) -> Path | None:
    exact = audio.with_name(f"{audio.stem} - licença.txt")
    if exact.exists():
        return exact
    for p in sorted(audio.parent.glob(f"{audio.stem} - licen*.txt")):
        return p
    return None


PLATFORM_NAMES = ("instagram", "facebook", "tiktok", "youtube", "ads")


def _num(text: str, label: str) -> float | None:
    m = re.search(rf"^\s*{label}\s*:\s*(-?\d+(?:[.,]\d+)?)", text, re.M | re.I)
    return float(m.group(1).replace(",", ".")) if m else None


def parse_note(text: str) -> dict:
    """Licence note -> catalog metadata. Additive fields (v1 readers ignore them):
    origin     "generated" when the "Origem:" line says the track was made by code (musicgen),
               "licensed" for any other note (a track without a note gets None in the scan)
    platforms  names from a "Plataformas:" line (instagram, facebook, tiktok, youtube, ads), else None
    approved   False when an "Aprovação:" line says "pendente", True for any other text, None without the line
    bpm / dropAt / outroAt  only for generated tracks: the exact values the generator wrote
               ("BPM:", "Virada:", "Final:")
    derivedFrom  only when the note has a "Derivada de: <id>" line (musicgen --from-track): the
               track this one is a reajuste of
    dropOn     only when the note has an "Âncora da virada: <anchor>" line (musicgen --edit/--drop-on,
               inherited by --from-track): the edit anchor the drop was fitted to; music.py apply
               uses it after --drop-on and the edit's music.dropOn"""
    out = {"title": None, "author": None, "sourceUrl": None, "contentIdFree": None,
           "origin": "licensed", "platforms": None, "approved": None}
    m = re.search(r'^\s*Faixa:\s*"([^"]+)"\s*,\s*de\s+(.+?)\s*$', text, re.M | re.I)
    if m:
        out["title"], out["author"] = m.group(1).strip(), m.group(2).strip()
    for key, field in (("T[ií]tulo", "title"), ("Autor|Artista", "author")):
        m = re.search(rf"^\s*(?:{key})\s*:\s*(.+?)\s*$", text, re.M | re.I)
        if m and not out[field]:
            out[field] = m.group(1).strip().strip('"')
    m = re.search(r"^\s*(?:P[aá]gina|URL|Fonte|Link)\s*:\s*(https?://\S+)", text, re.M | re.I) or re.search(r"https?://\S+", text)
    if m:
        out["sourceUrl"] = m.group(1) if m.lastindex else m.group(0)
    m = re.search(r"^\s*Content ID\s*:\s*(.+)$", text, re.M | re.I)
    if m:
        v = m.group(1).lower()
        # "a página não mostrava 'Content ID Registered'" -> free; a bare "registered" -> not free
        if re.search(r"\bn[ãa]o\b|\bsem\b|\bnot\b|\bno\b", v):
            out["contentIdFree"] = True
        elif "registered" in v or "registrad" in v:
            out["contentIdFree"] = False
    m = re.search(r"^\s*Origem\s*:\s*(.+)$", text, re.M | re.I)
    if m and re.search(r"gerad[ao] por c[óo]digo|musicgen|generated", m.group(1), re.I):
        out["origin"] = "generated"
    m = re.search(r"^\s*Plataformas?\s*:\s*(.+)$", text, re.M | re.I)
    if m:
        found = [p for p in PLATFORM_NAMES if re.search(rf"\b{p}\b", m.group(1), re.I)]
        out["platforms"] = found or None
    m = re.search(r"^\s*Aprova[çc][ãa]o\s*:\s*(.+)$", text, re.M | re.I)
    if m:
        out["approved"] = not re.search(r"pendente|pending|n[ãa]o aprovad", m.group(1), re.I)
    if out["origin"] == "generated":
        out["bpm"], out["dropAt"], out["outroAt"] = _num(text, "BPM"), _num(text, "Virada"), _num(text, "Final")
    m = re.search(r"^\s*Derivada de\s*:\s*([^\s(]+)", text, re.M | re.I)
    if m:
        out["derivedFrom"] = m.group(1)
    m = re.search(r"^\s*[ÂA]ncora da virada\s*:\s*([^\s(]+)", text, re.M | re.I)
    if m:
        out["dropOn"] = m.group(1)
    return out


def load_catalog(path: Path) -> dict:
    d = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(d, dict) or d.get("schema") != CATALOG_SCHEMA or d.get("version") != 1 or not isinstance(d.get("tracks"), list):
        raise ValueError(f"{path}: not a {CATALOG_SCHEMA} v1 document")
    ids = set()
    for t in d["tracks"]:
        if not isinstance(t, dict) or not isinstance(t.get("id"), str) or not isinstance(t.get("file"), str):
            raise ValueError(f"{path}: every track needs string 'id' and 'file'")
        if Path(t["file"]).name != t["file"]:
            raise ValueError(f"{path}: track {t['id']}: 'file' must be a file name inside the catalog folder")
        if t["id"] in ids:
            raise ValueError(f"{path}: duplicate track id {t['id']}")
        ids.add(t["id"])
    return d
