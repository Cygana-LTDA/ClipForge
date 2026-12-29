"""What a stage of the ad took from the shared cache (media/media_cache.py): the entries of words, why one is not there, and the report of
each stage, which says what was reused and what was made again."""
from __future__ import annotations

import json
import os
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder, scheduler/ and the repository on sys.path)
from media import media_cache  # noqa: E402

# ------------------------------------------------------------------ words entries

WORDS_VERSION = 1


def read_words_entry(path: Path):
    """Words of a shared entry ({..., "words": [...]}) or of a legacy per-folder entry (the bare
    list); None when absent or unreadable (an interrupted legacy writer could leave half a file)."""
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        return None
    return doc.get("words") if isinstance(doc, dict) else doc


def words_miss_reason(cid: str, start: str, duration: str) -> str:
    """Why a take interval has no words yet, from the other entries of the same source content
    (Portuguese, for the reuse summary)."""
    known = _scope.setdefault("known", {}) if _scope is not None else {}
    if cid not in known:
        # Snapshot at the first miss of the stage: reasons compare with the cache as the stage found
        # it, not with the takes it has just transcribed ("fonte nova" for every take of a new raw).
        metas = []
        for p in (p for folder in media_cache.source_folders("words", cid) if folder.is_dir() for p in folder.glob("*.json")):
            try:
                doc = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, ValueError):
                continue
            if isinstance(doc, dict) and doc.get("source") == cid:
                metas.append({k: doc.get(k) for k in ("start", "duration")})
        known[cid] = metas
    metas = known[cid]
    if not metas:
        return "fonte nova"
    def end_of(m) -> str | None:
        try:
            return f"{float(m['start']) + float(m['duration']):.4f}"
        except (KeyError, TypeError, ValueError):
            return None

    end = f"{float(start) + float(duration):.4f}"
    if any(m.get("start") == start and m.get("duration") == duration for m in metas):
        return "hotwords, idioma ou ffmpeg novos"
    if any(m.get("start") == start for m in metas):
        return "fim novo"
    if any(end_of(m) == end for m in metas):
        return "início novo"
    return "trecho novo"


# ------------------------------------------------------------------ reuse report
#
# <work>/.build-cache/reuse.json, rewritten section by section at the end of each stage that
# looks up the shared cache (inside the build's workspace lock, so no concurrent writer):
#
#   {"version": 1, "cacheDir": "<shared cache root>",
#    "sections": {
#      "<section>": {"updatedAt": "2026-12-09T12:00:00Z",
#                    "items": [{"take": "R1", "kind": "words" | "pcm16000" | "pcm48000" | "plate",
#                               "status": "shared" | "legacy" | "processed",
#                               "reason": null | "<why it was processed, Portuguese>"}]}}}
#
# Sections: "words" (words stage), "audio" (audio stage, written only when the stage rebuilds),
# "plates" (base stage, only when the base is rebuilt) and "rangePlates" (--range preview).
# status "shared" = shared cache hit, "legacy" = hit in the old per-folder <work>/cache (promoted
# to the shared cache), "processed" = Whisper / FFmpeg ran (reason "sem cache" when the caller
# disabled caching). Machine-readable on purpose: a build report will fold it in later.

REUSE_FILE = "reuse.json"
REUSE_VERSION = 1
_scope: dict | None = None

_LABELS = {  # kind -> (noun, reused, processed)
    "words": ("palavras", "reaproveitadas", "transcritas"),
    "pcm16000": ("áudio 16 kHz", "reaproveitado", "extraído"),
    "pcm48000": ("áudio 48 kHz", "reaproveitado", "extraído"),
    "plate": ("placas", "reaproveitadas", "codificadas"),
}
_STATUS = {"shared": "cache compartilhado", "legacy": "cache antigo da pasta"}


def note(take: str, kind: str, status: str, reason: str | None = None) -> None:
    """Record one lookup in the active reuse_scope (no-op outside one)."""
    if _scope is not None:
        _scope["items"].append({"take": take, "kind": kind, "status": status, "reason": reason})


def _grouped(items: list[dict], label_of) -> str:
    groups: dict[str, list[str]] = {}
    for it in items:
        groups.setdefault(label_of(it), []).append(it["take"])
    return ", ".join(", ".join(ids) + (f" ({label})" if label else "") for label, ids in groups.items())


def summary_lines(items: list[dict]) -> list[str]:
    """One line per kind, e.g. "palavras reaproveitadas: R1, R2 (cache compartilhado) ·
    transcritas: R3 (início novo)" or "palavras transcritas: R1, R2 (fonte nova)"."""
    lines = []
    for kind, (noun, reused_label, processed_label) in _LABELS.items():
        mine = [it for it in items if it["kind"] == kind]
        if not mine:
            continue
        reused = [it for it in mine if it["status"] != "processed"]
        done = [it for it in mine if it["status"] == "processed"]
        parts = []
        if reused:
            parts.append(f"{reused_label}: " + _grouped(reused, lambda it: _STATUS[it["status"]]))
        if done:
            parts.append(f"{processed_label}: " + _grouped(done, lambda it: it["reason"] or ""))
        lines.append(f"{noun} " + " · ".join(parts))
    return lines


@contextmanager
def reuse_scope(work: Path, section: str, log=print):
    """Collect note() calls of one stage; on success print the summary and store the section in
    <work>/.build-cache/reuse.json. A failed stage writes nothing (its report
    would be partial). A section whose items did not change is not rewritten, so a run that only
    hits the cache leaves the file byte-identical."""
    global _scope
    outer, _scope = _scope, {"items": []}
    try:
        yield _scope
        items = _scope["items"]
    finally:
        current, _scope = _scope, outer
    if not current["items"]:
        return
    for line in summary_lines(items):
        log(f"reaproveitamento ({section}): {line}")
    path = work / ".build-cache" / REUSE_FILE
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(doc, dict) or doc.get("version") != REUSE_VERSION or not isinstance(doc.get("sections"), dict):
            raise ValueError
    except (OSError, UnicodeError, ValueError):
        doc = {"version": REUSE_VERSION, "sections": {}}
    if doc["sections"].get(section, {}).get("items") == items and doc.get("cacheDir") == str(media_cache.root()):
        return
    doc["cacheDir"] = str(media_cache.root())
    doc["sections"][section] = {
        "updatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "items": items}
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = media_cache.temp_for(path)
    try:
        tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
