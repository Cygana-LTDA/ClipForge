"""What a track is, read from its licence note and from the catalog of its folder (clipforge.track-catalog v1), and the scan that writes the
catalog. The folder always comes from who calls: here nobody knows where the tracks of a machine are.

The scan never deletes, moves or rewrites a track or its licence note: it only writes catalogo.json, whole and at once, and keeps the entries whose
file disappeared."""
from __future__ import annotations

import json
import os
import re
import secrets
import time
from datetime import datetime, timezone
from pathlib import Path

from audio.analisar.batida import analyze, assess
from audio.base.processo import log, probe_duration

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


def save_catalog(path: Path, cat: dict) -> None:
    """The whole file goes to a temporary one beside it and takes its place at once: the application may be reading it. Windows refuses to
    replace a file someone has open, and who reads this one closes it in a moment."""
    tmp = path.with_name(f".{path.name}.{os.getpid()}-{secrets.token_hex(4)}.tmp")
    try:
        with open(tmp, "x", encoding="utf-8") as f:
            f.write(json.dumps(cat, ensure_ascii=False, indent=2) + "\n")
        for left in reversed(range(50)):
            try:
                os.replace(tmp, path)
                break
            except PermissionError:
                if not left:
                    raise
                time.sleep(0.01)
    finally:
        tmp.unlink(missing_ok=True)
    log(f"catálogo: {path} ({len(cat['tracks'])} faixas)")


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_catalog() -> dict:
    return {"schema": CATALOG_SCHEMA, "version": 1, "tracks": []}


def scan_track(cat: dict, f: Path) -> dict:
    """Measure one audio file and create/update its catalog entry (in place); returns the entry."""
    note = find_note(f)
    meta = parse_note(note.read_text(encoding="utf-8", errors="replace")) if note else {"origin": None}
    generated = meta.get("origin") == "generated"
    try:
        m = analyze(f, meta.get("dropAt") if generated else None)
    except RuntimeError:
        if not generated:
            raise
        m = None                     # e.g. a very short generated track: the note has the exact values
    t = next((x for x in cat["tracks"] if x["id"] == f.stem), None)
    if t is None:
        t = {"id": f.stem, "file": f.name, "title": None, "author": None, "sourceUrl": None,
             "licenseNote": None, "contentIdFree": None}
        cat["tracks"].append(t)
    # metadata is filled only where the catalog has nothing: a human edit is never replaced
    for k in ("title", "author", "sourceUrl", "contentIdFree", "origin", "platforms", "derivedFrom", "dropOn"):
        if t.get(k) is None and meta.get(k) is not None:
            t[k] = meta[k]
    for k in ("origin", "platforms"):
        t.setdefault(k, None)
    # approval follows the note (a pending generated track becomes approved when the note says so),
    # but an approval already recorded in the catalog is never taken back by the scan
    if t.get("approved") is not True and meta.get("approved") is not None:
        t["approved"] = meta["approved"]
    if t.get("licenseNote") is None and note:
        t["licenseNote"] = note.name
    duration = m["duration"] if m else round(probe_duration(f), 3)
    if generated and meta.get("bpm") and meta.get("dropAt") is not None:
        t.update({"duration": duration, "bpm": meta["bpm"], "dropAt": meta["dropAt"], "measuredAt": now_iso()})
        if meta.get("outroAt") is not None:
            t["outroAt"] = meta["outroAt"]
        a = assess(m, {"bpm": meta["bpm"], "dropAt": meta["dropAt"]}) if m else None
        t["measureCheck"] = measure_check(m, a)
        check = f"medido: {m['bpm']:.2f} BPM, virada {m['dropAt']:.2f} s; {a['text']}" if m else "medição indisponível"
        log(f"{f.name}: gerada por código, {duration:.1f} s, {meta['bpm']} BPM, drop {meta['dropAt']:.3f} s, "
                        f"final {meta.get('outroAt')} s (valores do gerador; {check}); "
                        f"aprovada: {'sim' if t.get('approved') else 'NÃO (ouvir antes de usar)'}")
    else:
        if m is None:
            raise RuntimeError(f"{f}: no measurement and no declared BPM/drop")
        t.update({"duration": m["duration"], "bpm": m["bpm"], "dropAt": m["dropAt"], "measuredAt": now_iso()})
        a = assess(m)
        t["measureCheck"] = measure_check(m, a)
        log(f"{f.name}: {m['duration']:.1f} s, {m['bpm']:.2f} BPM, drop {m['dropAt']:.2f} s "
                        f"(fase do bumbo {m['check']['kickPhase']:.3f}); {a['text']}; "
                        f"licença: {t.get('licenseNote') or 'NENHUMA (não aplicável)'}")
    return t


def measure_check(m: dict | None, a: dict | None) -> dict:
    """Catalog field measureCheck (additive, v1): the verdict of assess() and the measured values.
    For a generated track bpm/dropAt of the entry stay the generator's; this only records the check."""
    if m is None or a is None:
        return {"bpm": "não aplicável", "drop": "não aplicável", "lowConfidence": False, "reasons": [],
                "measured": None, "text": "medição indisponível"}
    return {"bpm": a["bpm"], "drop": a["drop"], "lowConfidence": a["lowConfidence"], "reasons": a["reasons"],
            "measured": {"bpm": m["bpm"], "dropAt": m["dropAt"]}, "text": a["text"]}


def scan(folder: Path, progress=None) -> dict:
    """Measure every track of the folder and write its catalog. `progress(percent)` is told after each one."""
    folder = Path(folder).resolve()
    cpath = folder / CATALOG_NAME
    cat = load_catalog(cpath) if cpath.exists() else new_catalog()
    files = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXT and not p.name.startswith("."))
    for i, f in enumerate(files):
        scan_track(cat, f)
        if progress:
            progress(100 * (i + 1) / max(1, len(files)))
    for t in cat["tracks"]:
        if not (folder / t["file"]).exists():
            log(f"! {t['id']}: {t['file']} não existe mais na pasta; entrada mantida")
    save_catalog(cpath, cat)
    return cat


def register(folder: Path, files: list[Path]) -> dict:
    """Add/update only `files` in folder/catalogo.json (a track just generated); every other entry
    is kept as it is. Returns the catalog."""
    folder = Path(folder).resolve()
    cpath = folder / CATALOG_NAME
    cat = load_catalog(cpath) if cpath.exists() else new_catalog()
    for f in files:
        f = Path(f).resolve()
        if f.parent != folder:
            raise ValueError(f"{f} is not inside {folder}")
        scan_track(cat, f)
    save_catalog(cpath, cat)
    return cat
