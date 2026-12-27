"""Paper edit: one row per take of an edit.json, to confirm roles, lines and pictures before (or after)
a render. Added 2026-12-07 after the Pixel skit «O chamado que todo T.I. recebe», where the roles of
each shot and the line under each reaction were checked by hand before the first render; the frames,
who appears / who speaks, the script excerpt and the skit note came on 2026-12-09 (brief §1: the
wrong reading of who should appear during the client's line cost three render rounds).

Per take: the frames the viewer will see (entry, middle, last), time on the video, the take id, who
appears and who speaks, the script excerpt, the picture (source, cutaway, ramp or freeze), the voice
(source, in and out, audio mode), the words Whisper heard (<work>/words.json, written by build.py
--stages words), the caption text (`|` breaks shown as " / ", `*keywords*` in bold) and notes: a
cutaway, a zoom, "fala ≠ legenda" when the heard words and the caption words differ, and warnings.

Frames (no render needed). Each thumbnail is ONE frame decoded from the raw file with a fast seek
(-ss before -i) through the take's own plate filter, plate_filters.take_video_filter: v2 normalization,
HDR tonemap (as `tonemap` and the probe decide), grade, frame (scale/crop) and zoom. For a cutaway
the frame comes from picture.source; for a ramp from the source time of that output frame
(adlib.ramp_times, nearest real frame, no motion interpolation); a freeze has its one held frame.
base.mp4 and the cached plates are never read: they can be stale (another edit, another grade),
and a single seek on the raw costs about as much as opening a plate. Thumbnails are 360x640 JPEGs
in <out>/paper-edit/, named by a hash of everything that reaches their pixels (FFmpeg build,
source file stamp, time, filter graph), so a re-run only decodes what changed; each one is written
to a temporary name and renamed. Unreferenced thumbnails of earlier runs are pruned (only files
named like ours). The decodes do not take the render queue: they are a few single-frame seeks.

Who appears / who speaks: the role of the picture source / of the voice source (--roles or the
notes' `roles`), with evidence when the work folder has it: ingest.json (`clipforge.vertical-ad-
ingest`: voice group low/high by pitch per word, `speech: false`) and speakers.json
(`clipforge.speaker-map`: presenter/offscreen per word). Both are looked up in --work, its parent
and the edit's folder; when malformed they are ignored with a warning (they are evidence, not
inputs of the edit).

Notes sidecar (optional, local; not a versioned contract, the edit.json stays the source of truth):
--notes FILE, else <edit stem>.paper-notes.json or paper-notes.json next to the edit.
  {
    "version": 1,                                         optional, only 1
    "roles": {"IMG_0205": "Cliente", "IMG_0208": "T.I."}, source id -> who is in it (--roles wins)
    "takes": {"R1": {"script": "CLIENTE: Oi, por favor...", excerpt / moment of the script
                     "action": "atende o telefone",       what the one who appears does
                     "appears": "T.I. ouvindo",           replaces the role of the picture source
                     "speaks": "Cliente (voz da Elen)"}}, replaces the role of the voice source
    "note": {"text": "free text shown first in the note",
             "cast": "Leon faz os dois papéis; a Elen só empresta a voz",
             "outtakes": ["IMG_0221: bastidor", {"source": "IMG_0205", "why": "olha a Elen gravar"}],
             "changes": ["A versão 2 do chamado não foi gravada"]}
  }
Every key is checked: an unknown key, a role of an undeclared source or a note for an unknown take
is an error (exit 2), never ignored.

Skit note («bilhete»): shown when the edit is a skit (a cutaway take, two or more roled sources, or
a `note` in the sidecar). It lists the roles, one line per take saying whose line goes over whom
(«a fala de X vai sobre Y reagindo»), the pitch groups per role when ingest.json split two voices,
the takes left out (sidecar outtakes, ingest takes and declared sources the edit does not use; an
outtake that the edit uses is a warning) and the changes versus the script (sidecar changes, plus
the takes with no script excerpt when others have one: a new shot must replace a script moment).

usage:
  .venv/Scripts/python.exe verticalad/scripts/material/paperedit.py EDIT.json --work DIR
       [--roles "IMG_0205=Cliente (telefone),IMG_0208=T.I."] [--notes paper-notes.json]
       [--format all|both|md|html|png] [--frames 3|1|0] [--jobs 4] [--out-dir DIR]

Writes into <out-dir or work>: paper-edit.md (image links), paper-edit.html (relative <img>, opens
from the folder), paper-edit.png (contact sheet: one row per take with its frames, time, who appears
and speaks and the caption, under the note; one image to send for approval) and paper-edit/ (the
thumbnails). `both` = md + html (the former default); `all` (default) adds the PNG. The outputs are
replaced on every run. Read-only for edit.json, words.json, the sidecar, the evidence and the raws.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import ad_files  # noqa: E402
import adcolor  # noqa: E402
import adlib  # noqa: E402
import layer_plan  # noqa: E402
import media_tools  # noqa: E402
import plate_filters  # noqa: E402
from build_cache import file_stamp, input_key, tool_stamp  # noqa: E402

AUDIO_MODE = {"voice": "", "ambient": "som ambiente", "mute": "mudo"}
COLUMNS = ["#", "Quadros", "No vídeo", "Trecho", "Aparece", "Fala", "Roteiro", "Imagem", "Voz", "Fala ouvida",
           "Legenda", "Obs."]

THUMB_W, THUMB_H = 360, 640                 # 1080x1920 / 3: the 9:16 frame of the delivery
THUMB_DIR = "paper-edit"
THUMB_NAME = re.compile(r"^[0-9a-f]{24}\.jpg$")   # the only names the prune may delete
FRAME_LABELS = ("entrada", "meio", "saída")

SHEET_W, SHEET_H = 162, 288                 # thumbnail size on the contact sheet
SHEET_GAP, SHEET_MARGIN = 8, 16
SHEET_TEXT_W = 900
SHEET_FONT, SHEET_LINE = 20, 27
SHEET_WRAP = 80                             # characters per line at SHEET_FONT in SHEET_TEXT_W
SHEET_WARN = "(!) "                         # not ⚠: the sheet fonts (Segoe UI, Arial) may not have that glyph
FONTS = ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf")
BOLD_FONTS = ("C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/System/Library/Fonts/Supplemental/Arial Bold.ttf")

NOTES_KEYS = {"version", "roles", "takes", "note"}
TAKE_NOTE_KEYS = ("script", "action", "appears", "speaks")
SKIT_NOTE_KEYS = {"cast", "outtakes", "changes", "text"}
EMPTY_NOTES = {"roles": {}, "takes": {}, "note": None}


# ------------------------------------------------------------------ roles and notes sidecar

def parse_roles(spec: str | None) -> dict[str, str]:
    """--roles "ID=Name,ID=Name" -> source id -> who is in it (edit.json has no field for this)."""
    roles = {}
    for part in (spec or "").split(","):
        if "=" in part:
            k, v = part.split("=", 1)
            roles[k.strip()] = v.strip()
    return roles


def _text(v, where: str) -> str:
    if not isinstance(v, str) or not v.strip():
        raise ValueError(f"{where} must be a non-empty string")
    return v.strip()


def validate_notes(d, ed: adlib.Edit, where: str = "paper-notes") -> dict:
    """Validated sidecar -> {"roles": {}, "takes": {id: {...}}, "note": {...} or None}. Invalid data
    is an error, never repaired: a typo in a take id would silently drop that take's script line."""
    if not isinstance(d, dict):
        raise ValueError(f"{where}: the file must hold a JSON object")
    extra = set(d) - NOTES_KEYS
    if extra:
        raise ValueError(f"{where}: unknown key(s) {', '.join(sorted(extra))} (allowed: {', '.join(sorted(NOTES_KEYS))})")
    if "version" in d and (isinstance(d["version"], bool) or d["version"] != 1):
        raise ValueError(f"{where}: version {d['version']!r} is not supported (only 1)")
    roles = d.get("roles", {})
    if not isinstance(roles, dict):
        raise ValueError(f"{where}: roles must be an object {{source id: who is in it}}")
    out_roles = {}
    for sid, v in roles.items():
        if sid not in ed.sources:
            raise ValueError(f"{where}: roles.{sid} is not a source of the edit ({', '.join(ed.sources) or 'none'})")
        out_roles[sid] = _text(v, f"{where}: roles.{sid}")
    takes = d.get("takes", {})
    if not isinstance(takes, dict):
        raise ValueError(f"{where}: takes must be an object {{take id: {{script, action, appears, speaks}}}}")
    ids = [k.id for k in ed.takes]
    out_takes = {}
    for tid, t in takes.items():
        if tid not in ids:
            raise ValueError(f"{where}: takes.{tid} is not a take of the edit ({', '.join(ids)})")
        if not isinstance(t, dict):
            raise ValueError(f"{where}: takes.{tid} must be an object")
        bad = set(t) - set(TAKE_NOTE_KEYS)
        if bad:
            raise ValueError(f"{where}: takes.{tid} has unknown key(s) {', '.join(sorted(bad))} "
                             f"(allowed: {', '.join(TAKE_NOTE_KEYS)})")
        out_takes[tid] = {k: _text(v, f"{where}: takes.{tid}.{k}") for k, v in t.items()}
    note = d.get("note")
    out_note = None
    if note is not None:
        if not isinstance(note, dict):
            raise ValueError(f"{where}: note must be an object")
        bad = set(note) - SKIT_NOTE_KEYS
        if bad:
            raise ValueError(f"{where}: note has unknown key(s) {', '.join(sorted(bad))} "
                             f"(allowed: {', '.join(sorted(SKIT_NOTE_KEYS))})")
        out_note = {k: _text(note[k], f"{where}: note.{k}") for k in ("cast", "text") if k in note}
        changes = note.get("changes", [])
        if not isinstance(changes, list):
            raise ValueError(f"{where}: note.changes must be a list of strings")
        out_note["changes"] = [_text(c, f"{where}: note.changes[{i}]") for i, c in enumerate(changes)]
        outtakes = note.get("outtakes", [])
        if not isinstance(outtakes, list):
            raise ValueError(f"{where}: note.outtakes must be a list")
        out_note["outtakes"] = []
        for i, o in enumerate(outtakes):
            w = f"{where}: note.outtakes[{i}]"
            if isinstance(o, str):
                out_note["outtakes"].append({"source": None, "why": _text(o, w)})
            elif isinstance(o, dict) and "source" in o and set(o) <= {"source", "why"}:
                out_note["outtakes"].append({"source": _text(o["source"], f"{w}.source"),
                                             "why": _text(o["why"], f"{w}.why") if "why" in o else ""})
            else:
                raise ValueError(f'{w} must be a string or {{"source": ..., "why": ...}}')
    return {"roles": out_roles, "takes": out_takes, "note": out_note}


def notes_path(ed: adlib.Edit, explicit: str | None) -> Path | None:
    if explicit:
        p = Path(explicit)
        if not p.is_file():
            raise ValueError(f"--notes {explicit}: file not found")
        return p
    for p in (ed.path.with_name(f"{ed.path.stem}.paper-notes.json"), ed.path.with_name("paper-notes.json")):
        if p.is_file():
            return p
    return None


def load_notes(ed: adlib.Edit, explicit: str | None = None) -> tuple[dict, Path | None]:
    p = notes_path(ed, explicit)
    if p is None:
        return dict(EMPTY_NOTES), None
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (UnicodeError, ValueError) as e:
        raise ValueError(f"{p.name}: invalid JSON ({e})") from None
    return validate_notes(d, ed, p.name), p


# ------------------------------------------------------------------ evidence: ingest.json, speakers.json

def _candidates(ed: adlib.Edit, work: Path, name: str) -> list[Path]:
    seen, out = set(), []
    for d in (work, work.parent, ed.path.parent):
        p = (d / name).resolve()
        if p not in seen and p.is_file():
            seen.add(p)
            out.append(p)
    return out


def _resolve_file(text: str, base: Path) -> set[Path]:
    """Paths an ingest/speakers file name may mean: they are written relative to the CWD of that
    run (usually the repository root), so try the CWD, the repository root and the JSON's folder."""
    q = Path(text)
    if q.is_absolute():
        return {q.resolve()}
    return {(r / q).resolve() for r in (Path.cwd(), ad_files.REPO, base)}


@dataclass
class Evidence:
    """Per raw file (resolved path): its words with the voice group (ingest.json) or the speaker
    label (speakers.json), in that file's own seconds."""
    ingest: dict = field(default_factory=dict)         # path -> {"speech": bool | None, "words": [...]}
    ingest_names: dict = field(default_factory=dict)   # lower-case name -> [paths]: folders may have moved
    ingest_split: bool = False
    ingest_files: list = field(default_factory=list)   # [(name, path)] in ingest order
    ingest_cids: dict = field(default_factory=dict)    # content id (ingest.json contentId) -> path key: raws moved
    speakers: dict = field(default_factory=dict)       # path -> [words with "speaker"]
    found: list = field(default_factory=list)          # files read, for the header

    def ingest_take(self, path: Path | None):
        if path is None:
            return None
        rp = path.resolve()
        if rp in self.ingest:
            return self.ingest[rp]
        cid = _content_id(rp) if self.ingest_cids else None
        if cid in self.ingest_cids:            # the folder was reorganised after the ingest
            return self.ingest[self.ingest_cids[cid]]
        same = self.ingest_names.get(path.name.lower(), [])
        return self.ingest[same[0]] if len(same) == 1 else None


def _content_id(path: Path) -> str | None:
    """media_cache.source_id (SHA-256, memoized per file version) or None for a missing file."""
    import media_cache
    try:
        return media_cache.source_id(path) if path.is_file() else None
    except (OSError, RuntimeError):
        return None


def load_evidence(ed: adlib.Edit, work: Path) -> Evidence:
    ev = Evidence()
    for p in _candidates(ed, work, "ingest.json"):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            if d.get("schema") != "clipforge.vertical-ad-ingest":
                continue
            found = Evidence()
            for t in d["takes"]:
                paths = _resolve_file(str(t["file"]), p.parent)
                hit = next((x for x in sorted(paths) if x.is_file()), min(paths))
                found.ingest[hit] = {"speech": t.get("speech"), "words": list(t.get("words") or [])}
                found.ingest_names.setdefault(hit.name.lower(), []).append(hit)
                found.ingest_files.append((str(t.get("name") or hit.name), hit))
                if isinstance(t.get("contentId"), str):
                    found.ingest_cids[t["contentId"]] = hit
            ev.ingest, ev.ingest_names, ev.ingest_files = found.ingest, found.ingest_names, found.ingest_files
            ev.ingest_cids = found.ingest_cids
            ev.ingest_split = bool((d.get("pitch") or {}).get("split"))
            ev.found.append(p)
            break
        except (OSError, UnicodeError, ValueError, KeyError, TypeError, AttributeError) as e:
            media_tools.log(f"! {p}: ignorado ({e!r})")
    for p in _candidates(ed, work, "speakers.json"):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            if d.get("schema", "clipforge.speaker-map") != "clipforge.speaker-map" or "source" not in d:
                continue
            words = [w for w in d.get("words", []) if isinstance(w, dict) and "speaker" in w]
            for x in _resolve_file(str(d["source"]), p.parent):
                ev.speakers[x] = words
            ev.found.append(p)
        except (OSError, UnicodeError, ValueError, KeyError, TypeError, AttributeError) as e:
            media_tools.log(f"! {p}: ignorado ({e!r})")
    return ev


def _inside(w: dict, a: float, b: float) -> bool:
    try:
        mid = (float(w["start"]) + float(w["end"])) / 2
    except (KeyError, TypeError, ValueError):
        return False
    return a <= mid <= b


VOICE_NAME = {"high": "aguda", "low": "grave"}


def voice_evidence(k: adlib.Take, ev: Evidence) -> tuple[str, str | None, list[str]]:
    """(text for the «Fala» cell, pitch group "high"/"low" or None, warnings) of a voice take."""
    if k.audio != "voice" or k.source_path is None:
        return "", None, []
    parts, warns, group = [], [], None
    it = ev.ingest_take(k.source_path)
    if it is not None:
        if it["speech"] is False:
            warns.append("ingest: sem fala acima de −40 dB nesta tomada")
        ws = [w for w in it["words"] if isinstance(w, dict) and _inside(w, k.start, k.end)]
        groups = [w.get("voice") for w in ws if w.get("voice") in VOICE_NAME]
        f0 = sorted(float(w["f0"]) for w in ws if isinstance(w.get("f0"), (int, float)) and w["f0"])
        if groups:
            hi, lo = groups.count("high"), groups.count("low")
            # a stray word of the other group (a breath, «Ah») does not make two voices
            if hi and lo and min(hi, lo) >= max(1, len(groups) // 4):
                parts.append("duas vozes (aguda e grave)")
                warns.append("ingest: duas vozes no trecho")
            else:
                group = "high" if hi >= lo else "low"
                parts.append(f"voz {VOICE_NAME[group]}")
        if f0 and ev.ingest_split:
            parts.append(f"~{f0[len(f0) // 2]:.0f} Hz")
    sp = ev.speakers.get(k.source_path.resolve())
    if sp:
        ws = [w for w in sp if _inside(w, k.start, k.end)]
        off = sum(1 for w in ws if w.get("speaker") == "offscreen")
        if ws and off * 2 > len(ws):
            parts.append("fora de quadro")
            if not is_cutaway(k):
                # the Pixel 001 mistake: a voice that is not the person on screen, under that person
                warns.append("voz de fora de quadro sobre o próprio plano: use picture (contraplano) ou outra tomada")
        elif off:
            warns.append(f"speakers.json: {off} de {len(ws)} palavras de fora de quadro")
    return ", ".join(parts), group, warns


# ------------------------------------------------------------------ thumbnails

@dataclass
class Shot:
    label: str
    t: float                    # seconds of the picture source
    path: Path | None = None    # thumbnail; None when it could not be made
    error: str | None = None


def frame_times(ed: adlib.Edit, k: adlib.Take, first: bool, count: int = 3) -> list[tuple[str, float]]:
    """(label, picture-source seconds) of the entry, middle and last OUTPUT frame of the take. The
    entry is the frame on screen at the take's out time: in the first take the intro lead frames
    come before it (build_plates seeks the lead earlier, or stretches a ramp over it)."""
    if count <= 0:
        return []
    if k.video_freeze:
        return [("congelado", k.video_start)]
    picks = [0, k.frames // 2, k.frames - 1] if count > 1 else [0]
    labels = {}
    for i, lab in zip(picks, FRAME_LABELS):
        labels.setdefault(i, lab)             # a 1-2 frame take keeps one thumbnail per frame
    idx = sorted(labels)
    ramp = k.video_ramp
    if ramp:
        lf = int(round(ed.lead * ed.fps)) if first else 0
        times = adlib.ramp_times(k.frames + lf, ed.fps, ramp["end"] - k.video_start, ramp["from"], ramp["to"])
        return [(labels[i], k.video_start + times[lf + i]) for i in idx]
    return [(labels[i], k.video_start + i / ed.fps) for i in idx]


def shown_clock(ed: adlib.Edit, k: adlib.Take, label: str) -> int:
    """The frame of the ad a thumbnail shows, for a grade that moves."""
    return int(round(k.out * ed.fps)) + {"meio": k.frames // 2, "saída": k.frames - 1}.get(label, 0)


def fit_problem(ed: adlib.Edit, k: adlib.Take, probe: dict) -> str | None:
    """The crop check of take_plates.check_v2_sources as a warning instead of an exception: the paper
    edit still has to show every other take."""
    w, h = probe["width"], probe["height"]
    if ed.version >= 2:
        w, h = layer_plan.normalized_size(w, h)
    sc, cx, cy = float(k.frame["scale"]), int(k.frame["cropX"]), int(k.frame["cropY"])
    sw, sh = int(w * sc), int(h * sc)
    if cx + 1080 > sw or cy + 1920 > sh:
        return f"enquadramento não cabe: corte 1080x1920 em ({cx},{cy}) numa placa {sw}x{sh}"
    return None


def thumb_filter(ed: adlib.Edit, k: adlib.Take, hdr: bool, clock: int | None = None) -> str:
    tonemap = layer_plan.wants_tonemap(k.video_tonemap, hdr)
    vf = plate_filters.take_video_filter(ed, k, tonemap, colour=adcolor.plate(ed, k, tonemap, clock=clock, count=1))
    return f"{vf},scale={THUMB_W}:{THUMB_H}:flags=bicubic"


def extract_thumb(src: str, t: float, vf: str, dst: Path) -> None:
    """One frame at `t` seconds of `src` through `vf`, written atomically to dst. -ss before -i is
    the fast input seek (nearest keyframe, then an exact decode), as in build_plates."""
    tmp = dst.with_name(f".{dst.stem}.{os.getpid()}-{threading.get_ident()}.jpg")
    try:
        media_tools.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.4f}", "-i", src, "-frames:v", "1", "-an",
                         "-vf", vf, "-q:v", "3", "-update", "1", str(tmp)])
        if not tmp.is_file() or not tmp.stat().st_size:
            # FFmpeg exits 0 without writing anything when the seek lands past the last frame
            raise RuntimeError(f"nenhum quadro em {t:.2f} s (depois do fim do arquivo?)")
        os.replace(tmp, dst)
    finally:
        tmp.unlink(missing_ok=True)


def make_thumbnails(ed: adlib.Edit, folder: Path, count: int = 3, jobs: int = 4) -> tuple[dict, dict, dict]:
    """({take id: [Shot]}, {take id: framing problem}, stats). One bad take never stops the rest."""
    shots: dict[str, list[Shot]] = {}
    problems: dict[str, str] = {}
    stats = {"cached": 0, "decoded": 0, "failed": 0}
    if count <= 0:
        return shots, problems, stats
    paths = sorted({k.video_path for k in ed.takes if k.video_path is not None and k.video_path.is_file()})

    def probe(p: Path):
        try:
            return p, media_tools.probe_source(str(p))
        except (RuntimeError, ValueError, KeyError) as e:
            return p, e

    with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        probes = dict(pool.map(probe, paths))
    ff = tool_stamp("ffmpeg")
    todo: dict[Path, tuple[str, str, list[Shot]]] = {}
    for i, k in enumerate(ed.takes):
        times = frame_times(ed, k, i == 0, count)
        src = k.video_path
        pr = probes.get(src) if src is not None else None
        why = None
        if pr is None:
            why = f"arquivo não encontrado: {src.name if src else k.video_source}"
        elif isinstance(pr, Exception):
            why = f"ffprobe falhou: {str(pr).splitlines()[0][:160]}"
        elif fit_problem(ed, k, pr):
            why = problems[k.id] = fit_problem(ed, k, pr)
        if why:
            shots[k.id] = [Shot(lab, t, error=why) for lab, t in times]
            stats["failed"] += len(times)
            continue
        try:
            filters = {lab: thumb_filter(ed, k, pr["hdr"], shown_clock(ed, k, lab)) for lab, _ in times}
        except (RuntimeError, ValueError) as e:        # only the colour can fail here: the text of the ad still has to be read
            shots[k.id] = [Shot(lab, t, error=str(e).splitlines()[0][:200]) for lab, t in times]
            stats["failed"] += len(times)
            continue
        stamp = file_stamp(src)
        row = []
        for lab, t in times:
            vf = filters[lab]
            dst = folder / f"{input_key('paper-thumb-v1', ff, stamp, f'{t:.4f}', vf)[:24]}.jpg"
            s = Shot(lab, t, dst)
            row.append(s)
            if file_stamp(dst) is not None:
                stats["cached"] += 1
            else:
                # two takes can show the same frame (a cutaway on the frame a take starts on):
                # decode it once; two writers of one name would only waste a decode
                todo.setdefault(dst, (str(src), vf, []))[2].append(s)
        shots[k.id] = row
    if todo:
        folder.mkdir(parents=True, exist_ok=True)

        def decode(item):
            dst, (src, vf, group) = item
            try:
                extract_thumb(src, group[0].t, vf, dst)
            except RuntimeError as e:
                for s in group:
                    s.error, s.path = str(e).splitlines()[0][:200], None

        with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
            list(pool.map(decode, todo.items()))
        stats["decoded"] = sum(1 for _, _, g in todo.values() if g[0].path is not None)
        stats["failed"] += sum(len(g) for _, _, g in todo.values() if g[0].path is None)
    prune_thumbnails(folder, {s.path for row in shots.values() for s in row if s.path})
    return shots, problems, stats


def prune_thumbnails(folder: Path, keep: set) -> None:
    """Delete the thumbnails of earlier runs. Only names matching THUMB_NAME (a 24-hex hash, which
    this script alone writes), so nothing else put in the folder is ever touched."""
    if not folder.is_dir():
        return
    keep = {p.resolve() for p in keep}
    for p in folder.iterdir():
        if THUMB_NAME.match(p.name) and p.resolve() not in keep:
            p.unlink(missing_ok=True)


# ------------------------------------------------------------------ rows

def norm_words(text: str) -> list[str]:
    """Words for comparing speech and caption: no `|`, `*` or punctuation, lower case."""
    return [w for w in re.sub(r"[^\w\s]", " ", text.replace("|", " ").replace("*", "").lower()).split() if w]


def who(sid: str, roles: dict) -> str:
    return f"{sid} ({roles[sid]})" if sid in roles else sid


def role_label(sid: str, roles: dict) -> str:
    """«Cliente (IMG_0205)»: the role first, it is what the reader checks."""
    return f"{roles[sid]} ({sid})" if sid in roles else sid


def is_cutaway(k: adlib.Take) -> bool:
    return bool(k.picture) and k.picture["source"] != k.source


def rows(ed, words: dict | None, roles: dict, notes: dict | None = None, ev: Evidence | None = None,
         shots: dict | None = None, problems: dict | None = None) -> list[dict]:
    notes = notes or EMPTY_NOTES
    out = []
    for i, k in enumerate(ed.takes, 1):
        tn = notes["takes"].get(k.id, {})
        pic = k.picture
        if pic:
            img = f"{who(pic['source'], roles)} a partir de {float(pic['start']):.2f} s"
            sp = pic.get("speed")
            if sp and sp["from"] == sp["to"]:
                img += f", a {float(sp['from']):g}x constante"
            elif sp:
                img += f", rampa {float(sp['from']):g}x → {float(sp.get('to', 1.0)):g}x"
            if pic.get("freeze"):
                img += ", congelada"
        else:
            img = f"{who(k.source, roles)} (a mesma tomada)"
        voice = f"{who(k.source, roles)} {k.start:.2f}–{k.end:.2f} s"
        if AUDIO_MODE.get(k.audio):
            voice += f", {AUDIO_MODE[k.audio]}"
        heard = None if words is None else " ".join(w[0] for w in words.get(k.id, []))
        appears = tn.get("appears") or role_label(k.video_source, roles)
        if tn.get("action"):
            appears += f": {tn['action']}"
        ev_text, group, warnings = voice_evidence(k, ev) if ev else ("", None, [])
        if k.audio == "voice":
            speaks = tn.get("speaks") or role_label(k.source, roles)
            if ev_text:
                speaks += f", {ev_text}"
        else:
            speaks = f"ninguém ({AUDIO_MODE[k.audio]})"
        notes_ = []
        if is_cutaway(k):
            notes_.append(f"corte: a imagem de {who(pic['source'], roles)} sobre a voz de {who(k.source, roles)}")
        if abs(k.zoom - 1.0) > 1e-6:
            notes_.append(f"zoom {k.zoom:g}")
        hidden = getattr(k, "caption_hidden", False)
        if hidden:
            notes_.append("legenda escondida (caption.hide)")
        warnings = list(warnings)
        if k.audio == "voice" and not hidden and heard is not None and norm_words(heard) != norm_words(k.text):
            warnings.insert(0, "fala ≠ legenda")
        if k.audio == "voice" and words is not None and not heard:
            warnings.insert(0, "sem palavras transcritas")
        if problems and k.id in problems:
            warnings.append(problems[k.id])
        out.append({"n": i, "time": (k.out, k.out_end), "id": k.id, "picture": img, "voice": voice,
                    "heard": heard, "text": k.text if k.audio == "voice" else "", "notes": notes_,
                    "warnings": warnings, "appears": appears, "speaks": speaks, "group": group,
                    "script": tn.get("script", ""), "shots": (shots or {}).get(k.id, []), "take": k})
    return out


# ------------------------------------------------------------------ skit note

def skit_detected(ed: adlib.Edit, roles: dict, notes: dict) -> bool:
    used = {k.source for k in ed.takes} | {k.video_source for k in ed.takes}
    return (any(is_cutaway(k) for k in ed.takes) or len({roles[s] for s in used if s in roles}) >= 2
            or notes.get("note") is not None)


def skit_note(ed: adlib.Edit, table: list[dict], roles: dict, notes: dict, ev: Evidence) -> list[tuple[str, list[str]]]:
    """Sections of the «bilhete»: [(title, lines)]. Lines starting with "! " are warnings."""
    note = notes.get("note") or {}
    secs = []
    if note.get("text"):
        secs.append(("Recado", [note["text"]]))
    used = []
    for k in ed.takes:
        for s in (k.video_source, k.source):
            if s not in used:
                used.append(s)
    by_role: dict[str, list[str]] = {}
    for s in used:
        if s in roles:
            by_role.setdefault(roles[s], []).append(s)
    lines = [f"{role}: {', '.join(sids)}" for role, sids in by_role.items()]
    if note.get("cast"):
        lines.append(note["cast"])
    unnamed = [s for s in used if s not in roles]
    if unnamed:
        lines.append(f"! sem papel: {', '.join(unnamed)} (use --roles ou roles no paper-notes.json)")
    secs.append(("Papéis", lines))

    lines = []
    for r in table:
        k = r["take"]
        if k.audio != "voice":
            lines.append(f"{k.id}: plano sem fala de {r['appears']} ({AUDIO_MODE[k.audio]})")
            continue
        speaker = notes["takes"].get(k.id, {}).get("speaks") or role_label(k.source, roles)
        if is_cutaway(k):
            how = ""
            if k.video_ramp and k.video_ramp["from"] == k.video_ramp["to"]:
                how = f", a {k.video_ramp['from']:g}x constante"
            elif k.video_ramp:
                how = f", em rampa {k.video_ramp['from']:g}x → {k.video_ramp['to']:g}x"
            elif k.video_freeze:
                how = ", congelado"
            lines.append(f"{k.id}: a fala de {speaker} vai sobre {r['appears']} reagindo{how}")
        elif k.picture:
            lines.append(f"{k.id}: {speaker} fala sobre o próprio plano, imagem de {k.video_start:.2f} s")
        else:
            lines.append(f"{k.id}: {speaker} fala no próprio plano")
    secs.append(("Quem aparece em cada fala", lines))

    if ev.ingest_split:
        by_group: dict[str, list[str]] = {}
        for r in table:
            if r["group"]:
                by_group.setdefault(r["group"], []).append(r["id"])
        lines = []
        for g in ("high", "low"):
            if g in by_group:
                ids = by_group[g]
                whom = sorted({role_label(ed.take(t).source, roles) for t in ids})
                lines.append(f"voz {VOICE_NAME[g]}: {', '.join(ids)} ({'; '.join(whom)})")
        if lines:
            secs.append(("Vozes (ingest.json, por altura)", lines))

    lines = []
    used_files = {p.resolve() for k in ed.takes for p in (k.source_path, k.video_path) if p}
    used_names = {p.name.lower() for p in used_files} | {p.stem.lower() for p in used_files}
    for o in note.get("outtakes", []):
        src = o["source"]
        lines.append(f"{src}: {o['why']}" if src and o["why"] else (src or o["why"]))
        if src and (src in used or src.lower() in used_names):
            lines.append(f"! {src} está marcado como bastidor e entra na montagem")
    left = [s for s in ed.sources if s not in used]
    if left:
        lines.append(f"declaradas e não usadas: {', '.join(left)}")
    used_cids = {_content_id(p) for p in used_files} if ev.ingest_cids else set()
    moved = {p for c, p in ev.ingest_cids.items() if c in used_cids}
    out_ingest = [n for n, p in ev.ingest_files if p not in used_files and p.name.lower() not in used_names and p not in moved]
    if out_ingest:
        lines.append(f"tomadas do ingest fora da montagem: {', '.join(out_ingest)} (confirme se são bastidor)")
    if lines:
        secs.append(("Bastidores e tomadas fora", lines))

    lines = list(note.get("changes", []))
    if any(r["script"] for r in table):
        missing = [r["id"] for r in table if not r["script"]]
        if missing:
            lines.append(f"sem momento do roteiro: {', '.join(missing)} (plano novo? ligue ao momento que ele substitui)")
    if lines:
        secs.append(("Mudanças em relação ao roteiro", lines))
    return secs


# ------------------------------------------------------------------ md and html

def caption_md(text: str) -> str:
    t = re.sub(r"\*(\S+)", r"**\1**", text.replace("|", " / "))
    return t.replace("\n", " ")


def caption_html(text: str) -> str:
    return re.sub(r"\*(\S+)", r"<b>\1</b>", html.escape(text).replace("|", " / "))


def caption_plain(text: str) -> str:
    return text.replace("|", " / ").replace("*", "").replace("\n", " ")


def md_cell(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", " ") if s else "—"


def header(ed, words: dict | None, stats: dict | None = None, ev: Evidence | None = None) -> list[str]:
    d = ed.data
    end = f"cartão final de {ed.end_frames / ed.fps:.2f} s a partir de {ed.end_card:.2f} s" if ed.end_frames else "sem cartão final"
    lines = [f"Marca {d.get('brand', '?')}, variante {ed.variant}, {len(ed.takes)} trechos, {ed.total:.2f} s "
             f"(abertura {ed.intro:.2f} s, {end})."]
    if words is None:
        lines.append("Sem words.json na pasta de trabalho: rode `build.py --stages words` para ver a fala ouvida.")
    if stats and stats.get("failed"):
        lines.append(f"Quadros: {stats['failed']} sem imagem (veja a coluna Quadros).")
    if ev and ev.found:
        lines.append("Evidência de voz: " + ", ".join(p.name for p in ev.found) + ".")
    return lines


def rel(path: Path, base: Path) -> str:
    return os.path.relpath(path, base).replace(os.sep, "/")


def shots_md(r: dict, base: Path) -> str:
    out = [f"![{r['id']} {s.label}]({rel(s.path, base)})" if s.path else f"sem quadro ({s.error})" for s in r["shots"]]
    return md_cell(" ".join(out))


def note_line(x: str) -> str:
    return f"⚠ {x[2:]}" if x.startswith("! ") else x


def render_md(ed, table: list[dict], words, base: Path, note=None, stats=None, ev=None) -> str:
    out = [f"# Paper edit: {ed.data.get('title', ed.path.stem)}", "", *header(ed, words, stats, ev), ""]
    if note:
        out += ["## Bilhete do esquete", ""]
        for title, lines in note:
            out += [f"**{title}**", "", *[f"- {note_line(x)}" for x in lines], ""]
    out += ["| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
    for r in table:
        a, b = r["time"]
        cells = [str(r["n"]), shots_md(r, base), f"{a:.2f}–{b:.2f} ({b - a:.2f} s)", r["id"], md_cell(r["appears"]),
                 md_cell(r["speaks"]), md_cell(r["script"]), md_cell(r["picture"]), md_cell(r["voice"]),
                 md_cell(r["heard"] or ""), caption_md(r["text"]).replace("|", "\\|") if r["text"] else "—",
                 md_cell("; ".join(r["notes"] + r["warnings"]))]
        out.append("| " + " | ".join(cells) + " |")
    out += ["", f"Gerado de `{ed.path.name}` e `words.json`. A fonte é o edit.json."]
    return "\n".join(out) + "\n"


def render_html(ed, table: list[dict], words, base: Path, note=None, stats=None, ev=None) -> str:
    e = html.escape
    title = e(str(ed.data.get("title", ed.path.stem)))
    body = []
    for r in table:
        a, b = r["time"]
        notes = "<br>".join([e(n) for n in r["notes"]] + [f'<span class="warn">{e(n)}</span>' for n in r["warnings"]])
        frames = "".join(
            f'<a href="{e(rel(s.path, base))}"><img src="{e(rel(s.path, base))}" alt="{e(r["id"])} {e(s.label)}" '
            f'title="{e(s.label)}: {s.t:.2f} s da fonte"></a>' if s.path else
            f'<span class="nof" title="{e(s.error or "")}">sem quadro</span>' for s in r["shots"]) or "—"
        body.append("<tr>" + "".join(f"<td>{c}</td>" for c in [
            r["n"], f'<div class="frames">{frames}</div>', f"{a:.2f}–{b:.2f}<br><small>{b - a:.2f} s</small>",
            f"<b>{e(r['id'])}</b>", e(r["appears"]), e(r["speaks"]), e(r["script"]) or "—", e(r["picture"]),
            e(r["voice"]), e(r["heard"]) if r["heard"] else "—", caption_html(r["text"]) if r["text"] else "—",
            notes]) + "</tr>")
    head = "".join(f"<th>{e(c)}</th>" for c in COLUMNS)
    info = "".join(f"<p>{e(x).replace('`build.py --stages words`', '<code>build.py --stages words</code>')}</p>"
                   for x in header(ed, words, stats, ev))
    bilhete = ""
    if note:
        parts = []
        for t, lines in note:
            items = "".join(f'<li class="warn">{e(x[2:])}</li>' if x.startswith("! ") else f"<li>{e(x)}</li>" for x in lines)
            parts.append(f"<h3>{e(t)}</h3><ul>{items}</ul>")
        bilhete = f'<section class="note"><h2>Bilhete do esquete</h2>{"".join(parts)}</section>'
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>Paper edit: {title}</title>
<style>
body{{font:14px/1.45 system-ui,Segoe UI,sans-serif;margin:24px;color:#1d1d1f;background:#fff}}
h1{{font-size:20px;margin:0 0 6px}} p{{margin:2px 0;color:#555}}
.note{{border:1px solid #d9d9de;background:#fbfbfd;padding:8px 14px;margin-top:14px;max-width:1100px}}
.note h2{{font-size:16px;margin:4px 0}} .note h3{{font-size:14px;margin:8px 0 2px}} .note ul{{margin:0;padding-left:20px}}
table{{border-collapse:collapse;margin-top:16px;width:100%}}
th,td{{border:1px solid #d9d9de;padding:6px 8px;vertical-align:top;text-align:left}}
th{{background:#f3f3f6;font-weight:600}} tr:nth-child(even) td{{background:#fafafc}}
td:nth-child(1),td:nth-child(3),td:nth-child(4){{white-space:nowrap}} small{{color:#777}}
.frames{{display:flex;gap:4px;align-items:flex-start}}
.frames img{{width:72px;height:128px;display:block;border-radius:3px;background:#222}}
.frames a:first-child img{{width:120px;height:213px}}
.nof{{display:inline-block;width:72px;height:128px;background:#e5e5ea;color:#777;font-size:11px;text-align:center;line-height:128px}}
.warn{{color:#b42318;font-weight:600}} code{{background:#f3f3f6;padding:0 3px}}
</style></head><body>
<h1>Paper edit: {title}</h1>
{info}
{bilhete}
<table><thead><tr>{head}</tr></thead><tbody>
{chr(10).join(body)}
</tbody></table>
<p><small>Gerado de {e(ed.path.name)} e words.json. A fonte é o edit.json.</small></p>
</body></html>
"""


# ------------------------------------------------------------------ contact sheet (png)

def find_font(candidates) -> str | None:
    return next((f for f in candidates if Path(f).is_file()), None)


def ff_path(path: str) -> str:
    """A path as a filtergraph option value: '/' separators, the drive colon escaped, quoted."""
    return "'" + path.replace("\\", "/").replace(":", "\\:") + "'"


def wrap(text: str, width: int = SHEET_WRAP) -> list[str]:
    return textwrap.wrap(text, width=width, break_long_words=True, break_on_hyphens=False) or [""]


def sheet_row_text(r: dict) -> tuple[str, list[str]]:
    a, b = r["time"]
    head = f"{r['n']}. {r['id']}    {a:.2f}–{b:.2f} s ({b - a:.2f} s)"
    body = wrap(f"Aparece: {r['appears']}") + wrap(f"Fala: {r['speaks']}")
    if r["text"]:
        body += wrap(f"Legenda: {caption_plain(r['text'])}")
    if r["script"]:
        body += wrap(f"Roteiro: {r['script']}")
    body += wrap(f"Imagem: {r['picture']}")
    extra = r["notes"] + [SHEET_WARN + w for w in r["warnings"]]
    if extra:
        body += wrap("Obs.: " + "; ".join(extra))
    fails = [s.error for s in r["shots"] if not s.path and s.error]
    if fails:
        body += wrap(f"Sem quadro: {fails[0]}")
    max_lines = (SHEET_H - SHEET_LINE) // SHEET_LINE
    if len(body) > max_lines:
        body = body[:max_lines - 1] + [body[max_lines - 1][:SHEET_WRAP - 1] + "…"]
    return head, body


def run_graph(inputs: list[str], tdir: Path, out: Path) -> subprocess.CompletedProcess:
    """FFmpeg 7+ reads a filtergraph file with `-/filter_complex`; older builds only know the
    `-filter_complex_script` that 9.x removed. The graph is a file because 13 takes x 3 thumbnails
    plus the text options get close to the Windows command-line limit."""
    r = None
    for opt in ("-/filter_complex", "-filter_complex_script"):
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, opt, "graph.txt", "-map", "[out]",
                            "-frames:v", "1", "-update", "1", str(out)],
                           cwd=tdir, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode == 0 or "nrecognized option" not in r.stderr:
            break
    return r


def render_sheet(ed, table: list[dict], words, note, out: Path, stats=None, ev=None) -> Path | None:
    """paper-edit.png: one FFmpeg run over a white canvas, the thumbnails overlaid and every text
    line drawn by its own drawtext at a fixed y (drawtext's own line pitch depends on the font's
    metrics, which made the rows overflow). Each line is read from a text file with
    expansion=none, so no text needs filtergraph escaping (':' '%' quotes and accents come
    through); FFmpeg runs with the text files' folder as its CWD and opens them by bare name. The
    files are written as bytes, one line each: a text-mode write on Windows turns a newline into
    CR LF and drawtext breaks on both. Without a known font file the sheet has no text: drawtext
    without fontfile needs fontconfig, which crashes on Windows (see ingest.py)."""
    regular, bold = find_font(FONTS), find_font(BOLD_FONTS)
    bold = bold or regular
    n_thumbs = max((len(r["shots"]) for r in table), default=0)
    thumbs_w = n_thumbs * SHEET_W + max(0, n_thumbs - 1) * SHEET_GAP
    tx = SHEET_MARGIN + thumbs_w + (SHEET_GAP * 2 if n_thumbs else 0)
    width = tx + SHEET_TEXT_W
    texts = []                                  # (x, y, bold, size, colour, text)
    texts.append((SHEET_MARGIN, SHEET_MARGIN, True, 28, "0x1d1d1f", f"Montagem no papel: {ed.data.get('title', ed.path.stem)}"))
    y = SHEET_MARGIN + 48
    for x in header(ed, words, stats, ev):
        for ln in wrap(x.replace("`", ""), SHEET_WRAP + 40):
            texts.append((SHEET_MARGIN, y, False, SHEET_FONT, "0x333333", ln))
            y += SHEET_LINE
    if note:
        y += SHEET_LINE // 2
        texts.append((SHEET_MARGIN, y, True, SHEET_FONT + 2, "0x1d1d1f", "Bilhete do esquete"))
        y += SHEET_LINE + 4
        for t, lines in note:
            texts.append((SHEET_MARGIN, y, True, SHEET_FONT, "0x1d1d1f", t))
            y += SHEET_LINE
            for x in lines:
                warn = x.startswith("! ")
                for j, ln in enumerate(wrap(x[2:] if warn else x, SHEET_WRAP + 36)):
                    lead = (SHEET_WARN if warn else "• ") if j == 0 else "   "
                    texts.append((SHEET_MARGIN + 16, y, False, SHEET_FONT, "0x9a1a12" if warn else "0x333333", lead + ln))
                    y += SHEET_LINE
    head_h = y + SHEET_MARGIN
    row_h = SHEET_H + SHEET_GAP * 2
    height = head_h + len(table) * row_h + SHEET_MARGIN
    width, height = width + width % 2, height + height % 2
    inputs, chains, draws = [], [f"color=c=white:s={width}x{height}:r=1:d=1,format=rgb24[bg]"], []
    canvas, n_in, y = "[bg]", 0, head_h
    for r in table:
        draws.append(f"drawbox=x=0:y={y}:w={width}:h=1:color=0xd9d9de:t=fill")
        for si, s in enumerate(r["shots"]):
            x = SHEET_MARGIN + si * (SHEET_W + SHEET_GAP)
            if s.path:
                inputs += ["-i", str(s.path)]
                chains.append(f"[{n_in}:v]scale={SHEET_W}:{SHEET_H}:flags=bicubic,format=rgb24[t{n_in}]")
                chains.append(f"{canvas}[t{n_in}]overlay=x={x}:y={y + SHEET_GAP}[c{n_in}]")
                canvas = f"[c{n_in}]"
                n_in += 1
            else:
                draws.append(f"drawbox=x={x}:y={y + SHEET_GAP}:w={SHEET_W}:h={SHEET_H}:color=0xe5e5ea:t=fill")
        h_txt, body = sheet_row_text(r)
        texts.append((tx, y + SHEET_GAP, True, SHEET_FONT + 2, "0x1d1d1f", h_txt))
        colour = "0x9a1a12" if r["warnings"] else "0x333333"
        for j, ln in enumerate(body):
            texts.append((tx, y + SHEET_GAP + SHEET_LINE + 6 + j * SHEET_LINE, False, SHEET_FONT, colour, ln))
        y += row_h
    with tempfile.TemporaryDirectory(prefix="paperedit-") as td:
        tdir = Path(td)
        if regular:
            for i, (x, ty, is_bold, size, colour, txt) in enumerate(texts):
                if not txt.strip():
                    continue
                (tdir / f"t{i}.txt").write_bytes(txt.encode("utf-8"))
                draws.append(f"drawtext=fontfile={ff_path(bold if is_bold else regular)}:textfile=t{i}.txt:"
                             f"expansion=none:fontsize={size}:fontcolor={colour}:x={x}:y={ty}")
        else:
            media_tools.log("! paper-edit.png sem texto: nenhuma fonte conhecida encontrada")
        (tdir / "graph.txt").write_text(";".join(chains) + f";{canvas}" + ",".join(draws or ["null"]) + "[out]",
                                        encoding="utf-8")
        tmp = out.with_name(f".{out.stem}.{os.getpid()}.png")
        try:
            r = run_graph(inputs, tdir, tmp)
            if r.returncode != 0 or not tmp.is_file():
                # a sheet of an earlier edit must not be sent for approval as if it were this one
                out.unlink(missing_ok=True)
                media_tools.log(f"! paper-edit.png não gerado: {r.stderr.strip()[-400:]}")
                return None
            os.replace(tmp, out)
        finally:
            tmp.unlink(missing_ok=True)
    return out


# ------------------------------------------------------------------ main

def write_text(path: Path, text: str) -> None:
    tmp = path.with_name(f".{path.name}.tmp-{os.getpid()}")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


FORMATS = {"md": {"md"}, "html": {"html"}, "png": {"png"}, "both": {"md", "html"}, "all": {"md", "html", "png"}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("edit", help="edit.json of the video")
    ap.add_argument("--work", required=True, help="build folder (words.json; the output goes here by default)")
    ap.add_argument("--roles", help='who is in each source: "IMG_0205=Cliente,IMG_0208=T.I." (wins over the notes)')
    ap.add_argument("--notes", help="paper-notes.json (default: <edit>.paper-notes.json or paper-notes.json next to the edit)")
    ap.add_argument("--format", choices=sorted(FORMATS), default="all",
                    help="files to write; both = md and html (default all)")
    ap.add_argument("--frames", type=int, choices=[0, 1, 3], default=3, help="thumbnails per take: entry, middle, last")
    ap.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1), help="parallel FFmpeg decodes")
    ap.add_argument("--out-dir", help="where to write paper-edit.md/.html/.png and paper-edit/ (default: --work)")
    args = ap.parse_args(argv)
    t0 = time.perf_counter()
    ed = adlib.load_edit(args.edit)
    try:
        notes, npath = load_notes(ed, args.notes)
    except ValueError as e:
        media_tools.log(f"! {e}")
        return 2
    roles = {**notes["roles"], **parse_roles(args.roles)}
    work = Path(args.work).resolve()
    wpath = work / "words.json"
    words = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else None
    out_dir = Path(args.out_dir).resolve() if args.out_dir else work
    ev = load_evidence(ed, work)
    shots, problems, stats = make_thumbnails(ed, out_dir / THUMB_DIR, args.frames, args.jobs)
    t_frames = time.perf_counter() - t0
    table = rows(ed, words, roles, notes, ev, shots, problems)
    note = skit_note(ed, table, roles, notes, ev) if skit_detected(ed, roles, notes) else None
    out_dir.mkdir(parents=True, exist_ok=True)
    fmt = FORMATS[args.format]
    written = []
    if "md" in fmt:
        write_text(out_dir / "paper-edit.md", render_md(ed, table, words, out_dir, note, stats, ev))
        written.append(out_dir / "paper-edit.md")
    if "html" in fmt:
        write_text(out_dir / "paper-edit.html", render_html(ed, table, words, out_dir, note, stats, ev))
        written.append(out_dir / "paper-edit.html")
    if "png" in fmt:
        png = render_sheet(ed, table, words, note, out_dir / "paper-edit.png", stats, ev)
        if png:
            written.append(png)
    flagged = [f"{r['id']}: {'; '.join(r['warnings'])}" for r in table if r["warnings"]]
    flagged += [x[2:] for _, lines in (note or []) for x in lines if x.startswith("! ")]
    for f in flagged:
        media_tools.log(f"! {f}")
    if npath:
        media_tools.log(f"notas: {npath}")
    if args.frames:
        media_tools.log(f"quadros: {stats['decoded']} decodificados, {stats['cached']} do cache, {stats['failed']} sem imagem "
                        f"({t_frames:.1f} s)")
    media_tools.log(f"paper edit: {len(table)} trechos{', esquete' if note else ''} -> " + ", ".join(str(p) for p in written)
                    + f" ({time.perf_counter() - t0:.1f} s)")
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
