"""Build a vertical ad from edit.json (schema clipforge.vertical-ad-edit v1 or v2).

v1 has one raw `source` and one `frame`; v2 names a raw file per take (`sources` + takes[].source)
and may override `frame` per take. Take times are always seconds of the take's own raw file.

Stages (default: all, in order):
  words    transcribe each take without VAD, align it to the verified take text, correct the first
           and last word with the audio energy, write words.json, timing.js, captions.js and captions.json
           (captions.dropBackground: background voice, bgvoice.py, stays out of captions.js only)
  overlay  assemble the UI layer folder: the whole template/ folder + brand kit (brand.css, with the
           optional per-video `colors` overrides) + the video's timeline.js and optional scene.html /
           scene.css (`overlay.html` / `overlay.css` in edit.json)
  base     graded video plate: intro black, takes (HDR->SDR, grade, reframe, per-take zoom), end black;
           in v2 every source is first normalized to 1080 px wide at the output fps
  audio    voice (per-take loudness match + clean-up chain), music (drop on an anchor, ending splice),
           synthesized SFX, sidechain ducking and two-pass loudnorm
  frames   render the UI layer to PNG frames with alpha (renderer/frames.js, needs npm install once)
  compose  base + glitch windows + UI layer -> stems/video.mp4 (BT.709 tagged, no audio), then the
           delivered MP4 = remux of that video + mix.wav (AAC), stems/stems.json
           (clipforge.vertical-ad-stems v1) and the cover PNG

usage: .venv/Scripts/python.exe verticalad/scripts/montagem/build.py EDIT.json --work DIR
       [--stages words,overlay,...] [--workers 2] [--output OUT.mp4] [--cover-output CAPA.png]
       [--overwrite] [--hook main,B,C] [--range A:B] [--cache-dir DIR] [--no-whisper]
       [--blocks | --no-blocks]
A relative `output` / `cover.output` starts at the edit.json folder, like every path of the document
(until 2026-12-24 it started at the repository root: a file found there is named in a warning and
left alone). The output path in edit.json is never overwritten unless --overwrite is given (deliveries are
numbered: 002, 003, ...). --output / --cover-output replace `output` / `cover.output` of edit.json
(paths relative to the current directory); the overwrite refusal applies to them as well.

--range A:B (seconds or anchors: 0:5, R1:R2+1.0, R1:word..end) previews only that interval of the
output timeline in DIR/preview/range-<a>-<b>.mp4: words/overlay/audio run as usual, base/frames/
compose render just the interval (see the range preview section). It never writes the delivery.

Shared cache (media_cache.py): Whisper words, take audio (16 and 48 kHz) and take plates live in
one machine-local cache shared by every work folder, `~/.cache/clipforge/vertical-ad/` (override:
--cache-dir or $CLIPFORGE_VA_CACHE_DIR). Keys are the source CONTENT (full SHA-256, memoized per
file version), the take interval and the processing settings, so a sibling edit of the same raws,
a hook or a copied/renamed raw reuse them; a modified raw misses. Entries of the old per-folder
DIR/cache/ still hit and are promoted. The words stage and the plates end with a reuse summary
("palavras reaproveitadas: R1, R2 (cache compartilhado) · transcritas: R3 (início novo)"), also
written to DIR/.build-cache/reuse.json. --no-whisper runs the words stage from cached words only
and fails naming the takes that need Whisper (it can run outside the Whisper queue).

--blocks (default off; CLIPFORGE_VERTICAL_AD_BLOCKS=1 turns it on, --no-blocks off): base and compose
by cached blocks (intro, each take cut every BLOCK_SECONDS, end card) in DIR/cache/blocks/, joined by
stream copy. A change re-encodes only the blocks whose plate, UI frames or glitch changed; the others
are copied bit for bit. The delivered bytes differ from the single pass, which stays the default so
an approved edit re-rendered as before is byte-identical. See the blocks section.

Stage outputs are written under temp names and moved into place at the end (plates in the cache,
blocks, base.mp4, ov/ + rects.json + frames-sigs.json, stems/ and the delivery); blocks, base.mp4,
ov/ and the videos are also checked for their frame count first, so an interrupted build leaves
the previous files in place.

Hooks (edit.json hooks[]): every hook is one more delivery, `<output> - <id>.mp4`, built in
DIR/hooks/<id>/ after the main version. --hook picks the versions to build (`main` = the edit
without hooks; default: main and every hook). A hook reuses the main build: Whisper words and
take plates come from the shared cache, and the frames stage copies every UI frame whose rendered
DOM is identical to one of the main render (frames-sigs.json), so a title-only hook re-renders
just the opening frames.

Reusable helpers for other scripts (music.py remixes audio without re-rendering frames):
  normalize_overlay_frames, encode_video, mux_delivery, write_stems_manifest, mix_settings,
  mix_filter, mix_tracks, brand_css, apply_color_overrides.
"""
import argparse
import bisect
import contextlib
import copy
import dataclasses
import difflib
import hashlib
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import adcolor
import adlib
import capgroups
import contact_shadow
import media_cache
import scene_light
import scene_mask
import scene_move
from build_cache import (StageReceipt, content_hash, file_stamp, input_key, tool_stamp,
                         tree_content, workspace_lock, write_json)
import sfx as sfxlib
import sfxfile
from render_lock import LONG, SHORT, BuildTurns, render_turn
from scheduler import note_reused

STAGES = ["words", "overlay", "base", "audio", "frames", "compose"]
RENDER_STAGES = {"base", "frames", "compose"}
REPO = adlib.MODULE_DIR.parent

# Mix defaults shared by stage_audio and the stems manifest (music.py remixes with the same values).
# musicDb -11 puts the ducked music ~19-21 dB under the voice (measured on the approved voices with
# the lote track; research 2026-12-02: 18-25 dB). It was -5 (13-15 dB) until 2026-12-02; edits that
# set mix.musicDb keep their level.
MIX_DEFAULTS = {"lufs": -14, "truePeak": -1.5, "musicDb": -11, "sfxDb": -3, "duckThreshold": 0.022, "duckRatio": 4.5}
# Delivery video encode. stems/video.mp4 is encoded once with these options; every delivered MP4
# (with or without music) is a remux of it, so changing them changes every future delivery.
X264_FINAL = ["-c:v", "libx264", "-profile:v", "high", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p"]
# the x264 options alone left primaries "unknown"; tag BT.709 in the bitstream instead
BT709_BSF = "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1"
STEMS_SCHEMA = "clipforge.vertical-ad-stems"
# Block mode (build.py --blocks, or CLIPFORGE_VERTICAL_AD_BLOCKS=1): see the "blocks" section.
BLOCKS_ENV = "CLIPFORGE_VERTICAL_AD_BLOCKS"
BASE_BLOCKS_MANIFEST = "base-blocks.json"


def mix_settings(d: dict) -> dict:
    """The edit's `mix` block with the defaults filled in (values keep their JSON types)."""
    return {**MIX_DEFAULTS, **(d.get("mix") or {})}


def old_delivery(ed: adlib.Edit, p: str) -> Path | None:
    """The file a relative `output` / `cover.output` names from the repository root, where these paths
    started until 2026-12-24, when it exists and is not the file the path names today."""
    old = REPO / p
    if Path(p).is_absolute() or not old.is_file() or old.resolve() == ed.rel(p).resolve():
        return None
    return old


def delivered_path(ed: adlib.Edit) -> Path:
    """The MP4 this edit already delivered, to be read: at its place, or at the old one when only that
    exists (a video built before the change)."""
    p = ed.data["output"]
    q = Path(p)
    if q.is_absolute():
        return q
    return ed.rel(p) if ed.rel(p).is_file() else old_delivery(ed, p) or ed.rel(p)


def old_delivery_warnings(ed: adlib.Edit, output: str | None = None, cover_output: str | None = None) -> list[str]:
    """What to say before a build whose edit.json already delivered to the old place. Nothing is moved,
    deleted or replaced there; the paths of the command line never changed meaning."""
    cover = (ed.data.get("cover") or {}).get("output")
    asked = [("output", ed.data["output"], output), ("cover.output", cover, cover_output)]
    return [f"{field} relativo agora parte da pasta do edit.json: vai para {ed.rel(p).resolve()}. Já existe um arquivo no "
            f"lugar antigo, {old.resolve()}, e ele fica como está"
            for field, p, override in asked if p and not override and (old := old_delivery(ed, p))]


def loudness(path: Path) -> float:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.findall(r"I:\s+(-?\d+(?:\.\d+)?) LUFS", r.stderr)
    if not m:
        raise RuntimeError(f"could not measure loudness of {path}")
    return float(m[-1])


# ------------------------------------------------------------------ words / captions

def valid_cached_words(words) -> bool:
    return isinstance(words, list) and all(
        isinstance(word, dict) and isinstance(word.get("text"), str) and all(
            type(word.get(f)) in (int, float) and math.isfinite(word[f]) for f in ("start", "end")
        ) and 0 <= word["start"] <= word["end"]
        for word in words
    )


# Tag of the Whisper model and decoding options of adlib.transcribe. Bump it when either changes:
# it is the only part of the words keys that names them.
WHISPER_TAG = "words-medium-novad-v2"
# Shared-cache key generation (media_cache); bump to orphan every shared entry of one kind.
SHARED_KEY = "shared-v1"


class WordsNotCached(RuntimeError):
    """The words stage ran cache-only (build.py --no-whisper, preview.py) and these voice takes
    have no cached Whisper words."""

    def __init__(self, takes: list[str]):
        self.takes = list(takes)
        super().__init__(f"tomadas sem palavras em cache: {', '.join(self.takes)}")


_whisper_forbidden = False
# build.py --redo-words: take ids whose cached words are ignored, and the entries already redone in this run (a hook
# shares the take of the main version: it is transcribed once).
_redo_takes: frozenset[str] = frozenset()
_redone: set[str] = set()


def take_interval(k: adlib.Take) -> tuple[str, str]:
    return f"{k.start:.4f}", f"{k.end - k.start:.4f}"


def legacy_words_path(k: adlib.Take, hot: str, lang: str, cache: Path) -> Path:
    """Per-folder entry of builds before the shared cache (key: source path/inode stamp). Only read:
    a hit is promoted to the shared cache so existing workspaces never transcribe again."""
    key = input_key(WHISPER_TAG, take_audio_key(k), tool_stamp("ffmpeg"), hot, lang)
    return cache / f"words-{key}.json"


def shared_words(k: adlib.Take, hot: str, lang: str) -> tuple[Path, dict]:
    """(entry path, metadata) of a take's words in the shared cache. The key is the source CONTENT,
    the take interval, the FFmpeg that extracts the 16 kHz audio and the Whisper settings."""
    cid = media_cache.source_id(take_source(k))
    start, duration = take_interval(k)
    key = input_key(WHISPER_TAG, SHARED_KEY, cid, start, duration, tool_stamp("ffmpeg"), hot, lang)
    meta = {"version": media_cache.WORDS_VERSION, "source": cid, "start": start, "duration": duration,
            "hotwords": hot, "language": lang, "model": WHISPER_TAG}
    return media_cache.entry("words", cid, key, ".json"), meta


def entry_problem(path: Path, meta: dict) -> str | None:
    """Why an existing words entry cannot be used, or None (also when there is no file). An entry like this is
    transcribed again and replaced: publish() keeps the first file, so it used to be transcribed in every build
    (unreadable) or to stop every build at the same take (no words)."""
    if not path.exists():
        return None
    words = media_cache.read_words_entry(path)
    if not valid_cached_words(words):
        return "entrada do cache ilegível"
    if not words:
        return "entrada do cache sem palavras"
    doc = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(doc, dict) and any(doc[field] != value for field, value in meta.items() if field in doc):
        return "entrada do cache de outro trecho"
    return None


def must_redo(k: adlib.Take, entry: Path) -> bool:
    return k.id in _redo_takes and entry.name not in _redone


def words_reason(k: adlib.Take, entry: Path, meta: dict) -> str:
    """Why the take goes to Whisper, for the reuse summary and --plan."""
    if must_redo(k, entry):
        return "pedido em --redo-words"
    return entry_problem(entry, meta) or media_cache.words_miss_reason(meta["source"], meta["start"], meta["duration"])


def lookup_words(k: adlib.Take, hot: str, lang: str, cache: Path, promote: bool = True) -> tuple[list | None, str | None]:
    """(words, "shared" | "legacy") from the caches without transcribing, or (None, None).
    `promote=False` only looks: missing_words() runs before the stage, and promoting there made
    the stage itself report legacy folder entries as "shared" (seen on the real Pixel cache)."""
    shared, meta = shared_words(k, hot, lang)
    if must_redo(k, shared):
        return None, None
    problem = entry_problem(shared, meta)
    words = None if problem else media_cache.read_words_entry(shared)
    if words:
        return words, "shared"
    words = media_cache.read_words_entry(legacy_words_path(k, hot, lang, cache))
    if words and valid_cached_words(words):
        if promote:
            (media_cache.replace_entry_json if problem else media_cache.write_entry_json)(shared, {**meta, "words": words})
        return words, "legacy"
    return None, None


def synthetic_words(k: adlib.Take, hot: str, lang: str) -> bool:
    """The take's cached words were written evenly spaced from the text by the Cenário 3D pilot
    (`synthetic: true` in the shared entry), not heard by Whisper: good for a draft of a room before
    the recording exists, never a temporal authority (docs/index.html#contratos)."""
    entry, meta = shared_words(k, hot, lang)
    if must_redo(k, entry) or entry_problem(entry, meta):
        return False                       # about to be replaced by what Whisper hears
    try:
        doc = json.loads(entry.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(doc, dict) and doc.get("synthetic") is True


def words_file_synthetic(work: Path) -> bool:
    try:
        doc = json.loads((work / "words.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(doc, dict) and doc.get("synthetic") is True


def synthetic_refusal(ed: adlib.Edit, work: Path, stages: list[str], allowed: bool) -> str | None:
    """Why these stages must not run over synthetic words, or None. A room at N7 (the delivery profile)
    is refused always: its events would follow times nobody said. A finished MP4 needs
    --allow-synthetic-words, which only a draft has a reason to pass."""
    if not words_file_synthetic(work):
        return None
    rooms = [sid for sid, s in ed.sources.items() if s.kind == "scene3d" and s.scene3d["profile"] == "N7" and scene3d_uses(ed, sid)]
    if rooms and RENDER_STAGES.intersection(stages):
        return (f"as palavras são sintéticas (words.json com synthetic: true) e a sala {', '.join(rooms)} está em N7, o perfil "
                "de entrega: grave a fala e rode a etapa words, ou use um perfil de prévia")
    if "compose" in stages and not allowed:
        return ("as palavras são sintéticas (words.json com synthetic: true): o vídeo não pode ser entregue. Grave a fala e "
                "rode a etapa words; para um rascunho, passe --allow-synthetic-words")
    return None


def has_sound(k: adlib.Take, wav: Path, synthetic: bool = False) -> bool:
    """False for a silent voice take over synthetic words (a draft before the recording). Any other
    silent voice take stops here with its reason: further on it was «could not measure loudness» or
    a loudnorm error about measured_I=-inf that named no take."""
    peak = adlib.peak_db(adlib.read_wav(wav)[0])
    if peak >= adlib.SILENT_PEAK_DB:
        return True
    if synthetic:
        return False
    raise RuntimeError(f"o take {k.id} não tem som: pico de {peak:.0f} dB entre {k.start:.2f} e {k.end:.2f} s de "
                       f"{Path(take_source(k)).name} (o mínimo é {adlib.SILENT_PEAK_DB:.0f} dB). Confira o áudio da gravação; "
                       'se ninguém fala no trecho, use "audio": "mute" ou "ambient"')


def missing_words(ed: adlib.Edit, cache: Path) -> list[str]:
    """Voice takes of the edit whose Whisper words are in no cache (shared or this folder's)."""
    d = ed.data
    hot, lang = d.get("hotwords", ""), d.get("language", "pt")
    return [k.id for k in ed.takes if k.audio == "voice" and lookup_words(k, hot, lang, cache, promote=False)[0] is None]


def cached_transcription(k: adlib.Take, a, hot: str, lang: str, cache: Path | None) -> list[dict]:
    """Whisper words of one take, cached in the shared cache (media_cache; key: source content,
    take times, hotwords, language, model). Re-running `words` after editing only the take text,
    building a hook or a sibling edit of the same raws in another work folder does not transcribe
    again. Entries of the old per-folder <cache>/words-*.json still hit and are promoted."""
    if cache is None:
        media_cache.note(k.id, "words", "processed", "sem cache")
        return adlib.transcribe(a, hot, lang)
    words, status = lookup_words(k, hot, lang, cache)
    if words is not None:
        adlib.log(f"take {k.id}: Whisper do cache {'compartilhado' if status == 'shared' else 'da pasta (promovido ao compartilhado)'}")
        media_cache.note(k.id, "words", status)
        return words
    if _whisper_forbidden:
        raise WordsNotCached([k.id])
    shared, meta = shared_words(k, hot, lang)
    reason = words_reason(k, shared, meta)
    wrong = must_redo(k, shared) or entry_problem(shared, meta) is not None
    ww = adlib.transcribe(a, hot, lang)
    if ww:                                 # «nobody speaks» is an error of the stage, never something to remember
        (media_cache.replace_entry_json if wrong else media_cache.write_entry_json)(shared, {**meta, "words": ww})
        _redone.add(shared.name)
    media_cache.note(k.id, "words", "processed", reason)
    return ww


def take_audio_key(k: adlib.Take) -> list:
    # Path/inode identity: keys of the per-folder legacy entries and of the audio stage receipt.
    # Keep it unchanged, or existing receipts and legacy entries stop matching.
    return [file_stamp(Path(take_source(k))), f"{k.start:.4f}", f"{k.end - k.start:.4f}"]


def take_pcm_paths(k: adlib.Take, sr: int, cache: Path) -> tuple[Path, Path]:
    """(shared entry, legacy per-folder entry) of a take's audio at `sr` Hz."""
    cid = media_cache.source_id(take_source(k))
    start, duration = take_interval(k)
    shared = media_cache.entry("pcm", cid, input_key("take-pcm-v1", SHARED_KEY, cid, start, duration, sr, tool_stamp("ffmpeg")), ".wav")
    return shared, cache / f"pcm-{input_key('take-pcm-v1', take_audio_key(k), sr, tool_stamp('ffmpeg'))}.wav"


def cached_take_pcm(k: adlib.Take, sr: int, cache: Path) -> tuple[Path | None, str | None]:
    """(file, "shared" | "legacy") of a take's cached audio at `sr` Hz without extracting or
    promoting it, or (None, None)."""
    shared, legacy = take_pcm_paths(k, sr, cache)
    if media_cache.has_file(shared):
        return shared, "shared"
    if file_stamp(legacy) is not None:
        return legacy, "legacy"
    return None, None


def extract_take_wav(k: adlib.Take, out: Path, sr: int, cache: Path | None) -> Path:
    if cache is None:
        out.unlink(missing_ok=True)      # may still be a hard link to a cache entry: never write through it
        media_cache.note(k.id, f"pcm{sr}", "processed", "sem cache")
        return adlib.extract_wav(take_source(k), out, k.start, k.end - k.start, sr=sr)
    shared, legacy = take_pcm_paths(k, sr, cache)
    if media_cache.has_file(shared):
        adlib.log(f"take {k.id}: áudio {sr} Hz do cache compartilhado")
        media_cache.note(k.id, f"pcm{sr}", "shared")
    elif file_stamp(legacy) is not None:
        media_cache.adopt(legacy, shared)
        adlib.log(f"take {k.id}: áudio {sr} Hz do cache da pasta (promovido ao compartilhado)")
        media_cache.note(k.id, f"pcm{sr}", "legacy")
    else:
        tmp = media_cache.temp_for(shared)
        try:
            adlib.extract_wav(take_source(k), tmp, k.start, k.end - k.start, sr=sr)
            media_cache.publish(tmp, shared)
        finally:
            tmp.unlink(missing_ok=True)
        media_cache.note(k.id, f"pcm{sr}", "processed")
    _link_or_copy(shared, out)
    return out


def stage_words(ed: adlib.Edit, work: Path, cache: Path | None = None, cache_only: bool = False):
    """Words stage with the reuse summary. cache_only: never load Whisper; fail with WordsNotCached
    (listing every voice take without cached words) before writing anything."""
    global _whisper_forbidden
    if cache_only:
        if cache is None:
            raise ValueError("cache_only needs the cache")
        missing = missing_words(ed, cache)
        if missing:
            raise WordsNotCached(missing)
    forbidden, _whisper_forbidden = _whisper_forbidden, cache_only
    try:
        with media_cache.reuse_scope(work, "words", adlib.log):
            _words_stage(ed, work, cache)
    finally:
        _whisper_forbidden = forbidden


def _words_stage(ed: adlib.Edit, work: Path, cache: Path | None = None, *, take_wav=None, take_words=None):
    """`take_wav(k)` / `take_words(k, audio)`: the 16 kHz take audio and its Whisper words (default:
    extracted and transcribed through the caches); build.py --plan passes cache-only readers."""
    d = ed.data
    hot = d.get("hotwords", "")
    cap = d.get("captions", {})
    max_words = int(cap.get("maxWords", 3))
    drop_bg = cap.get("dropBackground") is True
    all_words = {}
    synthetic = False
    for k in ed.takes:
        if k.audio != "voice":
            # B-roll (audio "ambient"/"mute"): nobody speaks, so no Whisper and no caption. Anchors
            # can still use the take start ("R5", "R5+0.4"), never its words.
            k.words = []
            all_words[k.id] = []
            adlib.log(f"take {k.id} out {k.out:.3f}-{k.out_end:.3f}  sem fala ({k.audio})")
            continue
        wav = take_wav(k) if take_wav else extract_take_wav(k, work / f"take_{k.id}16k.wav", adlib.SR, cache)
        fake = cache is not None and synthetic_words(k, hot, d.get("language", "pt"))
        synthetic = synthetic or fake
        has_sound(k, wav, fake)                # before Whisper: a silent take ends as «no speech recognized»
        a, sr = adlib.read_wav(wav)
        ww = take_words(k, a) if take_words else cached_transcription(k, a, hot, d.get("language", "pt"), cache)
        if not ww:
            raise RuntimeError(f"take {k.id}: o Whisper não ouviu fala entre {k.start:.2f} e {k.end:.2f} s de "
                               f"{Path(take_source(k)).name}. Confira start e end; se ninguém fala no trecho, use "
                               '"audio": "mute" ou "ambient"')
        tokens = adlib.parse_marked_text(k.text) if k.text else [{"text": w["text"], "kw": False, "group": None} for w in ww]
        extra_kw = {adlib.norm(x) for x in next(t for t in d["takes"] if t["id"] == k.id).get("keywords", [])}
        for t in tokens:
            t["kw"] = t["kw"] or adlib.norm(t["text"]) in extra_kw
        al = adlib.align_text(ww, tokens)
        background = background_tokens(k, al, ww, a, sr) if drop_bg else set()
        on, off = adlib.speech_edges(a, sr, thr=-38.0)
        if on is not None and abs(on - al[0]["start"]) < 0.6:
            al[0]["start"] = on            # Whisper starts the first word early
        if off is not None and abs(off - al[-1]["end"]) < 1.0:
            al[-1]["end"] = off            # ... and stretches the last one
        prev = -1.0
        for w in al:                       # keep onsets strictly increasing after alignment
            w["start"] = max(w["start"], prev + 0.02); prev = w["start"]
            w["end"] = max(w["end"], w["start"] + 0.05)
            w["start"] += k.out; w["end"] += k.out
        if al[-1]["end"] > k.out_end + 0.01:
            adlib.log(f"! take {k.id}: speech runs to {al[-1]['end']:.2f}, past the take end {k.out_end:.2f}")
        k.words = al
        all_words[k.id] = al
        for j in sorted(background):
            al[j]["background"] = True     # out of the caption groups only: timing.js keeps every word
        heard = " ".join(w["text"] for w in ww)
        adlib.log(f"take {k.id} out {k.out:.3f}-{k.out_end:.3f}  whisper: {heard}")
        if k.text and not fake and words_disagree(ww, tokens):
            adlib.log(f"! take {k.id}: menos da metade das palavras ouvidas está no text («{k.text}»), e os tempos da legenda "
                      f"saem errados. Confira start, end e text; se estiverem certos, refaça a transcrição guardada:\n  "
                      + redo_command(ed, work, [k.id]))

    # caption groups: '|' breaks in the take text win; otherwise greedy <= maxWords, breaking at
    # punctuation. Groups never cross a sentence end or a take boundary.
    problem_until = adlib.resolve(ed, cap["problemUntil"]) if cap.get("problemUntil") else -1
    join_short = cap.get("joinShort") is True
    groups = []
    for k in ed.takes:
        shown = caption_words(k.words) if drop_bg else k.words
        place = [i for i, w in enumerate(k.words) if not (drop_bg and w.get("background"))]     # index in the take
        groups += [{"take": k.id, "words": [shown[i] for i in g], "index": [place[i] for i in g]}
                   for g in capgroups.group_words(shown, max_words, join_short, d.get("language", "pt"))]
    caps = []
    for i, g in enumerate(groups):
        k = ed.take(g["take"])
        start = g["words"][0]["start"]
        nxt = groups[i + 1] if i + 1 < len(groups) else None
        end = nxt["words"][0]["start"] if nxt and nxt["take"] == g["take"] else k.out_end
        caps.append({"w": [[w["text"], round(w["start"], 3)] for w in g["words"]],
                     "k": [j for j, w in enumerate(g["words"]) if w["kw"]],
                     "c": "g" if start < problem_until else "p", "end": round(min(end, ed.end_card), 3)})
    timing = {
        "fps": ed.fps, "frames": ed.total_frames, "intro": ed.intro, "endCard": round(ed.end_card, 4), "total": round(ed.total, 4),
        "takes": [{"id": k.id, "out": round(k.out, 4), "end": round(k.out_end, 4), "src": [k.start, round(k.end, 4)], "zoom": k.zoom} for k in ed.takes],
        "words": {kid: [[w["text"], round(w["start"], 3), round(w["end"], 3)] for w in ws] for kid, ws in all_words.items()},
        "glitch": [[round(adlib.resolve(ed, g["at"]) - g.get("before", 0.0), 3), round(adlib.resolve(ed, g["at"]) + g.get("after", 0.3), 3)] for g in d.get("glitch", [])],
    }
    if ed.variant != "ad" or ed.end_card_mode != "card" or ed.hook:
        # additive keys, only when they differ from the approved ad (timing.js of ads is unchanged)
        timing.update({"variant": ed.variant, "endCardMode": ed.end_card_mode, "hook": (ed.hook or {}).get("id")})
    timing.update(layout_keys(ed))
    add_picture_timing(ed, timing)
    # `synthetic` is additive and only there when true: every reader looks takes up by id
    words_doc = {**timing["words"], "synthetic": True} if synthetic else timing["words"]
    if synthetic:
        adlib.log("! palavras sintéticas (espaçadas pelo texto, sem fala): só para rascunho, a entrega e a sala em N7 recusam")
    (work / "words.json").write_text(json.dumps(words_doc, ensure_ascii=False, indent=1), encoding="utf-8")
    adlib.write_js(work / "timing.js", "TIMING", timing)
    adlib.write_js(work / "captions.js", "CAPS", caps)
    hidden = {k.id for k in ed.takes if k.caption_hidden}
    write_json(work / "captions.json", capgroups.document(ed.fps, ed.total_frames, max_words, join_short, [
        {"take": g["take"], "start": round(g["words"][0]["start"], 3), "end": c["end"],
         "words": [{"index": i, "text": w["text"], "start": round(w["start"], 3), "keyword": bool(w["kw"])} for i, w in zip(g["index"], g["words"])],
         **({"hidden": True} if g["take"] in hidden else {})} for g, c in zip(groups, caps)], synthetic))
    adlib.log("captions: " + " | ".join(" ".join(w[0] for w in c["w"]) for c in caps))


# Widest average glyph of a line, in ems: shorter lines cannot reach the frame's edges, so no browser is opened.
WIDE_GLYPH, SCENE_CSS_SIZE = 0.75, 120           # scene.css may change the size: count its largest valid one


def cut_caption_lines(ed: adlib.Edit, work: Path) -> list[str]:
    """Warnings of the words stage: caption groups that leave the 1080 px frame, with the break to write.

    Until 12/2026 only the preview measured captions, and a piece went on with a sentence of the take's `text`
    cut on both sides. Measured like captions.fitSafe, in the overlay page itself, assembled in a scratch folder:
    <work>/overlay stays as it is. The timeline often does not exist yet, or asks for words that are not there: the
    page is then measured without the video's scene. Only warns, and never fails the stage."""
    import capstyle
    import safearea
    captions = ed.data.get("captions") or {}
    if captions.get("fitSafe") is True or not (work / "captions.js").is_file():
        return []                                  # fitSafe: the overlay stage breaks them
    sizes = [float((s or {}).get("size", 64)) for s in (captions.get("style"), *(k.caption for k in ed.takes))]
    size = SCENE_CSS_SIZE if ed.data["overlay"].get("css") else max(sizes)
    caps = safearea.read_caps(work / "captions.js")
    if all(len(safearea.caption_text(g)) * size * WIDE_GLYPH < 1080 for g in capstyle.drop_hidden(ed, caps)):
        return []
    scratch = work / ".build-cache"
    scratch.mkdir(exist_ok=True)
    why = None
    for scene in (True, False):
        with tempfile.TemporaryDirectory(prefix="captions-", dir=scratch) as tmp:
            dry, page = Path(tmp), copy.copy(ed)
            for name in ("timing.js", "captions.js"):
                shutil.copy2(work / name, dry / name)
            if not scene:
                (dry / "blank.js").write_text("setup({}, () => {});\n", encoding="utf-8")
                page.data = {**ed.data, "overlay": {"timeline": str(dry / "blank.js")}}
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    stage_overlay(page, dry, fit_captions=False)
                shown = safearea.read_caps(dry / "overlay" / "captions.js")
                return safearea.cut_captions(ed, shown, dry / "overlay" / "overlay.html", dry)
            except (OSError, RuntimeError, ValueError) as e:
                why = e
    return [f"! largura da legenda não medida: {why}"]


def words_disagree(heard: list[dict], tokens: list[dict]) -> bool:
    """Under half of the heard words are in the take text: another interval, or a wrong cache entry."""
    a, b = [adlib.norm(w["text"]) for w in heard], [adlib.norm(t["text"]) for t in tokens]
    same = sum(m.size for m in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_matching_blocks())
    return 2 * same < min(len(a), len(b))


def words_and_width(ed: adlib.Edit, work: Path, cache: Path, cache_only: bool) -> None:
    """The words stage of a build, then the warnings of the captions that leave the frame."""
    stage_words(ed, work, cache, cache_only)
    adlib.words_came_ready()
    for line in cut_caption_lines(ed, work):
        adlib.log(line)


def background_tokens(k: adlib.Take, al: list[dict], ww: list[dict], a, sr: int) -> set[int]:
    """captions.dropBackground (opt-in, 2026-12-10): indices of the take's caption tokens that are
    background voice, by the review's measure (bgvoice.py: heard words 25 dB or more under the
    median word level of the take, on the raw take audio `a`). `al` and `ww` are take-relative."""
    import bgvoice
    if len(ww) < bgvoice.BACKGROUND_MIN_WORDS:
        return set()
    levels = bgvoice.word_levels(a, sr, ww)
    med, flags = bgvoice.background_flags(levels)
    drops = bgvoice.caption_drops(al, ww, flags)
    for j in drops:
        adlib.log(f"take {k.id}: «{al[j]['text']}» em {k.out + al[j]['start']:.2f} s é voz de fundo "
                  f"(captions.dropBackground): fora da legenda")
    return set(drops)


def caption_words(words: list[dict]) -> list[dict]:
    """The take's words the caption shows (captions.dropBackground): the background ones leave.
    A removed word that ended a sentence still closes the caption group before it (`close`)."""
    shown = []
    for w in words:
        if not w.get("background"):
            shown.append(w)
        elif shown and re.search(r"[.!?]$", w["text"]):
            shown[-1] = {**shown[-1], "close": True}
    return shown


# Destinations whose covered zones the template's historical layout breaks: the intro title at
# y 228 (top band 269-288), the brand flash at x 40 (side margins 65/120) and the end card (500 px
# button + ring and a one-line sub-line past x 780, under TikTok's buttons). See references/style.md.
SAFE_LAYOUT_DESTINATIONS = {"meta-ads", "tiktok", "shorts"}


def layout_keys(ed: adlib.Edit) -> dict:
    """timing.js keys for the template layout. `safeLayout` (engine.js adds body.safe-layout and the
    overlay.html rules move title, brand flash and end card inside x 120-780 x y 288-1248) only when
    the edit DECLARES `destinations` with Meta ads, TikTok or Shorts. Edits without the field (every
    video approved before 2026-12-02) keep the historical layout and render byte-identically, even
    though review.py checks them against the four default destinations."""
    declared = ed.data.get("destinations")
    if declared and SAFE_LAYOUT_DESTINATIONS & set(declared):
        return {"safeLayout": True}
    return {}


def take_picture_timing(k: adlib.Take) -> dict:
    """TIMING.takes[i].picture: where the take's IMAGE comes from, exactly as build_plates cuts it.
    {"source", "start"} for every take (its own source and start when it has no takes[].picture),
    plus "freeze": true or "end" + "speed" {"from", "to"} (from == to: constant speed). The values
    are the edit's own floats, unrounded, so engine.js srcTime(t) lands on the plate's frame times."""
    pic = {"source": k.video_source, "start": k.video_start}
    if k.video_freeze:
        pic["freeze"] = True
    ramp = k.video_ramp
    if ramp:
        pic["end"] = ramp["end"]
        pic["speed"] = {"from": ramp["from"], "to": ramp["to"]}
    return pic


def add_picture_timing(ed: adlib.Edit, timing: dict) -> dict:
    """Source time of every output frame for the overlay (2026-12-09, Shiva Switch part 2: the boot
    stopwatch rebuilt the output -> raw mapping by hand and interpolated straight over a curved
    ramp). Adds TIMING.lead (the intro frames shown by the first plate, seconds) and
    TIMING.takes[i].picture (take_picture_timing); engine.js srcTime(t) reads them."""
    timing["lead"] = int(round(ed.lead * ed.fps)) / ed.fps
    by_id = {k.id: k for k in ed.takes}
    for t in timing["takes"]:
        t["picture"] = take_picture_timing(by_id[t["id"]])
    return timing


def refresh_picture_timing(ed: adlib.Edit, path: Path) -> None:
    """Rewrite the overlay's timing.js only when its picture keys no longer match the edit: a
    changed picture.speed or picture.start needs no words stage (it moves no word), but --stages
    overlay must still hand the new curve to the page. Untouched files keep their bytes, and so
    does a timing.js written before these keys existed (no "lead"): the words stage adds them."""
    try:
        timing = json.loads(path.read_text(encoding="utf-8").split("=", 1)[1].rstrip().rstrip(";"))
    except (ValueError, IndexError):
        return
    if not isinstance(timing, dict) or "lead" not in timing:
        return
    if [t.get("id") for t in timing.get("takes", [])] != [k.id for k in ed.takes]:
        return                      # stale takes: preview/build regenerate the words stage first
    before = json.dumps(timing, sort_keys=True)
    add_picture_timing(ed, timing)
    if json.dumps(timing, sort_keys=True) != before:
        adlib.write_js(path, "TIMING", timing)


def load_timing(ed: adlib.Edit, work: Path):
    t = json.loads((work / "timing.js").read_text(encoding="utf-8").split("=", 1)[1].rstrip().rstrip(";"))
    for k in ed.takes:
        k.words = [{"text": w[0], "start": w[1], "end": w[2]} for w in t["words"][k.id]]
    return t


# ------------------------------------------------------------------ overlay folder

def hex_rgb(h):
    h = h.lstrip("#"); return ",".join(str(int(h[i:i + 2], 16)) for i in (0, 2, 4))


def apply_color_overrides(kit: dict, overrides: dict | None) -> dict:
    """Kit colours with the edit's per-video `colors` applied (item 8: e.g. a chat-green problem
    phase for one video). A key the kit does not define is a colour of this video only, for its own
    timeline, scene.css or a variable the template reads with a fallback. The template reads no other,
    so the log names it: a typing error would otherwise change nothing, in silence."""
    own = sorted(set(overrides or {}) - set(kit))
    if own:
        adlib.log(f"! edit.json colors: {', '.join(own)} não está no kit e vale só neste vídeo, como var(--{own[0]}); "
                  f"o kit tem {', '.join(sorted(kit))}")
    return {**kit, **(overrides or {})}


def brand_css(colors: dict, font_name: str) -> str:
    css = [f"@font-face{{font-family:'BrandFont';src:url('{font_name}') format('truetype');font-weight:100 900}}",
           ":root{--font:'BrandFont';" + "".join(f"--{k}:{v};--{k}Rgb:{hex_rgb(v)};" for k, v in colors.items()) + "}"]
    return "\n".join(css) + "\n"


SCENE_MARKER = "<!--SCENE-->"
# Only a marker alone on its line is replaced: the template's header comment mentions the marker
# too, and injecting markup there would land inside (or break) that comment.
SCENE_MARKER_LINE = re.compile(r"^[ \t]*<!--SCENE-->[ \t]*$", re.M)


def inject_scene(html: str, scene_html: str | None, with_css: bool) -> str:
    """Per-video scene (item 3): scene.html replaces the template's <!--SCENE--> marker line and
    scene.css is linked after brand.css/template styles so the video's rules win."""
    if scene_html is not None:
        if SCENE_MARKER_LINE.search(html):
            html = SCENE_MARKER_LINE.sub(lambda _: scene_html, html, count=1)
        else:
            adlib.log(f"! template overlay.html has no {SCENE_MARKER} marker; scene.html copied but not injected")
    if with_css:
        if "</head>" not in html:
            raise ValueError("template overlay.html has no </head>: cannot link scene.css")
        html = html.replace("</head>", '<link rel="stylesheet" href="scene.css">\n</head>', 1)
    return html


SAFE_SCRIPTS = '<script src="safe.js"></script>\n<script src="fitsafe.js"></script>\n'
TIMELINE_TAG = '<script src="timeline.js"></script>'


def inject_fit_safe(html: str) -> str:
    """scenes.fitSafe: load safe.js (window.SAFE) and fitsafe.js after the scene library, right
    before the video's timeline.js, which is where the cards are created and rendered."""
    if TIMELINE_TAG not in html:
        raise ValueError("template overlay.html has no timeline.js script tag: cannot load fitsafe.js")
    return html.replace(TIMELINE_TAG, SAFE_SCRIPTS + TIMELINE_TAG, 1)


def stage_fit_safe(ed: adlib.Edit, ov: Path) -> bool:
    """scenes.fitSafe (opt-in, 2026-12-10): the Scenes cards stay in the safe area of the edit's
    destinations (renderer/fitsafe.js, the zones.free_box rule). Writes safe.js, copies fitsafe.js
    and loads both in overlay.html; without the field both files are removed (an overlay folder
    reused after turning it off must hash like a fresh one) and the page is the template's."""
    import zones
    files = (ov / "safe.js", ov / "fitsafe.js")
    if (ed.data.get("scenes") or {}).get("fitSafe") is not True:
        for f in files:
            f.unlink(missing_ok=True)
        return False
    rects = [list(r) for _, _, r in zones.unsafe_rects(zones.destinations_of(ed))]
    adlib.write_js(files[0], "SAFE", {"w": zones.W, "h": zones.H, "zones": rects})
    shutil.copy2(adlib.MODULE_DIR / "renderer" / "fitsafe.js", files[1])
    page = ov / "overlay.html"
    page.write_text(inject_fit_safe(page.read_text(encoding="utf-8")), encoding="utf-8")
    return True


LOGO_DEFAULT = "vertical"
# Appended to brand.css when the template's logo is a variant (edit.json `logo` or brand.json
# logos.onDark): on 01/12 the all-red logo lost contrast over the template's red glows, and on 07/12
# the rule became the all-red logo on a dark background with the red glow moved away from it, not
# another version of the logo. So the brand flash gets a dark halo instead of the red one and the
# end card's red glow moves down, behind the title and button. !important: the flash halo is an
# inline style and the template's own #endbg rule comes after brand.css.
LOGO_VARIANT_CSS = (
    "/* logo variant (edit.json logo / brand.json logos.onDark): dark halo, red glow away from the logo */\n"
    "#logoFlash>div{background:radial-gradient(circle,rgba(var(--bgRgb),.85),transparent 62%) !important}\n"
    "#endbg{background:radial-gradient(800px 800px at 50% 62%,rgba(var(--accentRgb),.34),transparent 70%),"
    "radial-gradient(1200px 900px at 50% 100%,rgba(var(--accentDeepRgb),.28),transparent 70%),var(--bg) !important}\n")


def overlay_logo_key(ed: adlib.Edit, logos: dict) -> str:
    """Key of brand.json `logos` shown by the template (#logoFlash, #eLogo): the edit's `logo`, else
    the kit's `onDark` (the variant for the dark backgrounds of the template), else `vertical`. Kits
    without `onDark` and edits without `logo` keep the logo every approved video used."""
    files = {k: v for k, v in logos.items() if k != "onDark"}
    default = logos.get("onDark", LOGO_DEFAULT)
    if default not in files:
        raise ValueError(f"brand {ed.data['brand']}: logos.onDark {default!r} is not a logo of the kit ({', '.join(files)})")
    key = ed.data.get("logo", default)
    if key not in files:
        raise ValueError(f"edit.json logo {key!r}: the {ed.data['brand']} kit has the logos {', '.join(files)}")
    return key


def stage_logos(ed: adlib.Edit, brand_dir: Path, logos: dict, ov: Path) -> str:
    """Brand logos of the overlay page: logo-vertical.svg is the logo the template shows
    (overlay_logo_key), logo-symbol.svg the icon, and every logo of the kit is also copied to
    logos/<key>.svg so a scene.html can use another one (<img src="logos/red.svg">) instead of
    pasting the SVG (Shiva 09/12). Returns the key shown."""
    key = overlay_logo_key(ed, logos)
    shutil.copy2(brand_dir / logos[key], ov / "logo-vertical.svg")
    shutil.copy2(brand_dir / logos["symbol"], ov / "logo-symbol.svg")
    folder = ov / "logos"
    shutil.rmtree(folder, ignore_errors=True)       # a previous build of another kit left its own logos
    folder.mkdir()
    for k, name in logos.items():
        if k != "onDark":
            shutil.copy2(brand_dir / name, folder / f"{k}{Path(name).suffix}")
    return key


DATA_SCRIPT = '<script src="data.js"></script>'


# ------------------------------------------------------------------ site sources

SITE_TAIL = 0.5          # seconds recorded past the last frame a take shows (and 1 s past the last scroll key)


def site_uses(ed: adlib.Edit, sid: str) -> bool:
    """True when a take shows source `sid`, as its picture or as one of its takes[].layers."""
    return any(k.video_source == sid or any(ly["source"] == sid for ly in k.layers or []) for k in ed.takes)


def site_needed_seconds(ed: adlib.Edit, sid: str) -> float:
    """Seconds of the site recording the takes show: the end of every picture and of every
    takes[].layers entry taken from `sid` (a layer runs at real speed from its start for the take)."""
    end = 0.0
    for k in ed.takes:
        for ly in k.layers or []:
            if ly["source"] == sid:
                end = max(end, ly["start"] + k.frames / ed.fps)
        if k.video_source != sid:
            continue
        start = k.video_start
        if k.video_freeze:
            e = start
        elif k.video_ramp:
            e = k.video_ramp["end"]
        else:
            e = start + k.frames / ed.fps
        end = max(end, e)
    return end


def site_spec(ed: adlib.Edit, sid: str) -> dict:
    s = ed.sources[sid]
    last_key = max(float(k["t"]) for k in s.site["scroll"])
    duration = float(math.ceil(max(last_key + 1.0, site_needed_seconds(ed, sid) + SITE_TAIL)))
    return {**s.site, "out": s.path.name, "duration": duration, "fps": ed.fps, "overwrite": True}


def adopt_old_video(video: Path, *beside: str) -> None:
    """A site or room video is looked for only under media_cache.root() (its path is also where the
    build writes it), but it may still be in the old cache folder of a checkout. Link it, and the files
    `beside` it (suffixes that replace .mp4), into the current root, so a site is not recorded again
    from a page that may have changed since. The old folder is never written: every writer of these
    files renames a new file over the link."""
    if media_cache.has_file(video):
        return
    names = [video.name, *(video.stem + x for x in beside)]
    old = [media_cache.lookup(Path(video.parent.name) / n) for n in names]
    if all(media_cache.has_file(p) for p in old):
        for p, n in zip(reversed(old), reversed(names)):       # the video last: it is what marks the entry
            media_cache.adopt(p, video.with_name(n))


def ensure_sites(ed: adlib.Edit) -> None:
    """sources.<id>.kind "site": records every site the takes show with renderer/site.cjs into the
    shared media cache (adlib.site_video_path), before the stages that read it (base cuts the plate
    from the video, overlay hands its scroll.json to the page). site.cjs skips a recording whose spec,
    duration and local files did not change; another build recording it is waited for."""
    renderer = adlib.MODULE_DIR / "renderer"
    site_js = renderer / "site.cjs"
    for sid, s in ed.sources.items():
        if s.kind != "site" or not site_uses(ed, sid):
            continue
        # sets NODE_PATH in a git worktree, for the node children below (`hash`, in site_status, loads no module)
        if not adlib.renderer_ready(renderer):
            raise RuntimeError(f"sources.{sid}: {adlib.renderer_missing(renderer)}")
        s.path.parent.mkdir(parents=True, exist_ok=True)
        adopt_old_video(s.path, ".scroll.json")
        spec_file = s.path.with_suffix(".spec.json")
        tmp = spec_file.with_name(f"{spec_file.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(site_spec(ed, sid), ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, spec_file)
        for attempt in range(2):
            r = subprocess.run(["node", str(site_js), "scroll", str(spec_file)], capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
            if r.returncode == 2 and attempt == 0:          # another build is recording it: wait, then check again
                adlib.log(f"source {sid}: site em gravação por outro build; aguardando")
                subprocess.run(["node", str(site_js), "wait", str(site_scroll_json(s.path)), "--timeout", "900"],
                               capture_output=True, text=True)
                continue
            break
        if r.returncode != 0:
            raise RuntimeError(f"sources.{sid}: site.cjs scroll failed ({r.returncode}): {(r.stderr or r.stdout)[-800:]}")
        adlib.log(f"source {sid}: site {s.site['url']} -> {s.path} ({r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ''})")


def site_scroll_json(video: Path) -> Path:
    return video.with_name(video.stem + ".scroll.json")


def site_status(ed: adlib.Edit) -> list[dict]:
    """build.py --plan: whether ensure_sites would record each site the takes show, by the same test
    as site.cjs scroll (spec hash from `site.cjs hash`, frame count, video size, local files)."""
    import hashlib
    import tempfile
    out = []
    site_js = adlib.MODULE_DIR / "renderer" / "site.cjs"
    for sid, s in ed.sources.items():
        if s.kind != "site" or not site_uses(ed, sid):
            continue
        video = s.path if s.path.is_file() else media_cache.lookup(Path("site") / s.path.name)   # adopt_old_video
        spec, sj = site_spec(ed, sid), site_scroll_json(video)
        item = {"source": sid, "status": "record", "file": str(video)}
        out.append(item)
        if not (video.is_file() and sj.is_file()) or s.path.with_name(s.path.name + ".part").exists():
            item["why"] = "rolagem ainda não gravada"
            continue
        try:
            doc = json.loads(sj.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            item["why"] = "scroll.json ilegível"
            continue
        with tempfile.TemporaryDirectory(prefix="clipforge-site-") as tmp:
            f = Path(tmp) / "spec.json"
            f.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
            r = subprocess.run(["node", str(site_js), "hash", str(f)], capture_output=True, text=True)
        def changed(path: str, digest: str) -> bool:
            try:
                return hashlib.sha256(Path(path).read_bytes()).hexdigest() != digest
            except OSError:
                return True
        if r.returncode != 0 or doc.get("specHash") != r.stdout.strip():
            item["why"] = "spec ou duração mudou"
        elif doc.get("frames") != round(spec["duration"] * spec["fps"]) or (doc.get("video") or {}).get("bytes") != video.stat().st_size:
            item["why"] = "vídeo incompleto ou de outra duração"
        elif any(changed(p, h) for p, h in (doc.get("files") or {}).items()):
            item["why"] = "arquivo local da página mudou"
        else:
            item["status"], item["why"] = "reuse", "spec, duração e arquivos conferem"
    return out


# ------------------------------------------------------------------ scene3d sources

# sources.<id>.kind "scene3d" (F5 of the Cenário 3D, docs/index.html#cenario-3d-anuncio;
# references/edit-json-fontes.md «Fonte scene3d»): a room the build renders with `python -m
# scene3d.render` before the first render stage of a run (base, frames, compose or the --range render;
# base is the one that reads the picture). The room video serves the main edit and every hook (scene3d_versions). The source video starts at frame 0
# of the scene (the start of its first covered take) and runs to the last frame a take of any version
# shows, so picture.start keeps its meaning of "seconds of the source". The Cenário 3D renders and caches
# one chunk per take (take hash + profile + versions): asking it again on every build is cheap when
# nothing changed, and a changed room re-renders only its own take. The scene is always timed by the MAIN
# edit (--edit) and its words.json: the edit's word indexes are the temporal authority
# (docs/index.html#cenario-3d-regras); a hook never re-times it (scene3d_hook_check).
SCENE3D_RESULT_SCHEMA = "clipforge.scene3d-render-result"
SCENE3D_CANCEL_GRACE_S = 30.0       # _run_scene3d: time the render gets to clean up after a Ctrl+C


def scene3d_uses(ed: adlib.Edit, sid: str) -> bool:
    return any(k.video_source == sid or any(ly["source"] == sid for ly in k.layers or []) for k in ed.takes)


def _scene3d_lib():
    """The Cenário 3D's pure-Python validator (repository root `scene3d/`), imported only when an edit
    has a scene3d source: edits without one never load it."""
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    from scene3d.validate.document import validate_file
    from scene3d.validate.edit import load_edit as load_scene_edit
    return validate_file, load_scene_edit


def resolve_scene3d(ed: adlib.Edit, sid: str):
    """The scene of source `sid` validated against THIS edit (the time authority). Raises ValueError with
    the validator's issues; returns scene3d's ResolvedScene."""
    validate_file, load_scene_edit = _scene3d_lib()
    s = ed.sources[sid]
    doc = s.scene3d["document"]
    if not doc.is_file():
        raise FileNotFoundError(f"sources.{sid}.document: {doc} not found")
    res = validate_file(doc, edit=load_scene_edit(ed.path))
    if not res.valid:
        lines = "; ".join(i.line() for i in res.issues if i.severity == "error")
        raise ValueError(f"sources.{sid}: o documento de cena {doc} é inválido contra este edit: {lines}")
    return res.resolved


def scene3d_frames(ed: adlib.Edit, sid: str, scene) -> int:
    """End frame (exclusive) of the scene the takes show, checked against the scene. A take the scene
    covers (timing.takes) must show its own place in the scene, in real time: its words drive the room's
    events, so picture.start is the take's start in the scene (scene3d.author attach writes it) and a
    freeze or a speed ramp there is refused. Other takes may show any part of the scene."""
    fps = ed.fps
    starts = {k.id: k.start_frame - scene.scene_start_frame for k in scene.edit.takes if k.id in scene.covered_takes}
    end = 0
    for i, k in enumerate(ed.takes):
        if k.video_source == sid:
            first = int(round(k.video_start * fps))
            if k.id in starts:
                if k.video_freeze or k.video_ramp:
                    raise ValueError(f"take {k.id}: picture.freeze/speed on scene3d source {sid}: the take is in the "
                                     "scene, whose room follows its words in real time")
                if abs(first - starts[k.id]) > 1:
                    raise ValueError(f"take {k.id}: picture.start {k.video_start:.3f} s, but take {k.id} starts at "
                                     f"{starts[k.id] / fps:.3f} s of scene {sid} (frame {starts[k.id]}); "
                                     "write the take's place in the scene (scene3d.author attach)")
            if i == 0 and k.video_start < ed.lead - 1e-9:
                raise ValueError(f"take {k.id}: the intro videoLead ({ed.lead} s) would start before frame 0 of scene {sid}")
            if k.video_freeze:
                e = first + 1
            elif k.video_ramp:
                e = int(math.ceil(k.video_ramp["end"] * fps - 1e-6))
            else:
                e = first + k.frames
            end = max(end, e)
        for ly in k.layers or []:
            if ly["source"] == sid:
                end = max(end, int(round(ly["start"] * fps)) + k.frames)
    if end > scene.total_frames:
        raise ValueError(f"sources.{sid}: the takes show the scene up to frame {end}, but it has {scene.total_frames} "
                         f"({scene.total_frames / fps:.2f} s)")
    return end


def scene3d_versions(ed: adlib.Edit) -> list[adlib.Edit]:
    """The main edit and every hook it declares (adlib.hook_data), whichever --hook selects: the room
    video is one file per document, edit and profile (adlib.scene3d_video_path) shared by all versions,
    so it must reach the last frame ANY version shows, and its length must not depend on the selection
    (a `--hook dor` build would otherwise cut the video a later main build needs)."""
    return [ed, *(adlib.load_edit(ed.path, hook=h) for h in ed.hook_ids)]


def scene3d_hook_check(main: adlib.Edit, hook: adlib.Edit, sid: str, scene) -> None:
    """A hook replaces opening takes keeping their ids (adlib.validate_hooks). The room is timed by the
    MAIN edit and its words.json (the time authority, docs/index.html#cenario-3d-regras): a take the
    scene covers follows the words of the main edit's take of that id. A hook whose take of that id
    shows the room but cuts other raw seconds (another source, start or end) would show the room's
    events at the main take's words, not at the words heard in the hook: refused, never re-timed."""
    by_id = {k.id: k for k in main.takes}
    for k in hook.takes:
        if k.id not in scene.covered_takes or k.id not in by_id:
            continue
        if not (k.video_source == sid or any(ly["source"] == sid for ly in k.layers or [])):
            continue
        m = by_id[k.id]
        if (k.source, round(k.start, 3), round(k.end, 3)) != (m.source, round(m.start, 3), round(m.end, 3)):
            raise ValueError(f"hook {hook.hook['id']}: take {k.id} shows scene {sid}, whose room follows the words of the "
                             f"main edit's take {k.id} ({m.source} {m.start:.3f}-{m.end:.3f} s), but the hook cuts "
                             f"{k.source} {k.start:.3f}-{k.end:.3f} s; show another source in this hook's take or give the "
                             "hook a take the scene does not cover")


def scene3d_render_dir(s: adlib.Source) -> Path:
    return s.path.with_name(s.path.stem)


def scene3d_command(ed: adlib.Edit, sid: str, end: int, words: Path | None) -> list[str]:
    s = ed.sources[sid]
    cmd = [sys.executable, "-m", "scene3d.render", "--document", str(s.scene3d["document"]),
           "--profile", s.scene3d["profile"], "--range", f"0:{end}", "--edit", str(ed.path),
           "--out", str(scene3d_render_dir(s))]
    if words is not None:
        cmd += ["--words", str(words)]
    return cmd


@contextlib.contextmanager
def _matte_turn(plan: "LayerPlan", what: str):
    """The machine turn of a matte made outside the build's render stages; none when the cache answers.

    Also none inside a turn this process (or whisper_lock.py, its parent) already holds: the matte's
    row asks for every slot and counts as the whole machine, so asking for the slots the held turn
    lacks would wait for that very turn to end. It then runs in the held turn, as in stage_base."""
    import matte as mattelib
    import scheduler
    cid, key, _ = plan.matte_key()
    if scheduler.holding_turn() or mattelib.cached_matte(cid, key):
        yield
        return
    with render_turn(what, kind=mattelib.JOB_KIND):
        if mattelib.cached_matte(cid, key):     # another build made it while this one waited
            note_reused()
        yield


def _scene3d_auto_mattes(ed: adlib.Edit, sid: str, scene) -> None:
    """An "auto" layer matte (matte.py, the shared cache base uses) of a take the scene covers is made
    before the room renders: the room casts the person's shadow from that alpha (scene3d/person), so
    without it the first build would render the room without the shadow and the next one with it."""
    lead = int(round(ed.lead * ed.fps))
    for i, k in enumerate(ed.takes):
        if k.video_source != sid or k.id not in scene.covered_takes or not k.layers:
            continue
        lf = lead if i == 0 else 0
        for plan in layer_plans(ed, k, k.frames + lf, lf):
            if plan.matte == "auto":
                adlib.log(f"take {k.id}: recorte automático antes do render da sala {sid}")
                with _matte_turn(plan, f"recorte do take {k.id} para a sala {sid}: {ed.path.parent.name}"):
                    plan.resolve()


def _run_scene3d(cmd: list[str], env: dict) -> None:
    """Runs the Cenário 3D render, logging its lines (a room can take minutes). Its exit codes: 0 ok,
    1 render failed, 2 invalid input, 130 cancelled (its partial files are already removed).

    The child writes UTF-8 (PYTHONIOENCODING), and each line is re-encoded to this process's own stdout
    encoding with replacement before logging: when the build's stdout is a pipe on Windows it is cp1252,
    and one character it cannot encode (an arrow, a U+FFFD) would otherwise abort the build mid-render."""
    env = {**env, "PYTHONIOENCODING": "utf-8"}
    proc = subprocess.Popen(cmd, cwd=str(REPO), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace")
    out_enc = getattr(sys.stdout, "encoding", None) or "utf-8"
    tail: list[str] = []
    try:
        for line in proc.stdout:
            line = line.rstrip().encode(out_enc, errors="replace").decode(out_enc, errors="replace")
            tail = (tail + [line])[-20:]
            adlib.log(f"  scene3d: {line}")
        code = proc.wait()
    except KeyboardInterrupt:
        # A console Ctrl+C reaches the render too (same console): it kills its Blender, removes its partial
        # files and gives its queue turn back, then exits 130 (scene3d/render/__main__.py). Terminating it at
        # once (TerminateProcess) would cut that cleanup and leave Blender rendering on the GPU outside the
        # queue, so the build waits for it; only a render still alive after the grace period is terminated.
        try:
            proc.wait(timeout=SCENE3D_CANCEL_GRACE_S)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait()
        raise
    if code != 0:
        raise RuntimeError(f"scene3d render failed ({code}): " + " | ".join(tail[-6:]))


def ensure_scene3d(ed: adlib.Edit, words: Path | None) -> list[dict]:
    """Renders every scene3d source the takes show (scene3d.render, through the machine's render queue
    and the Cenário 3D cache) and leaves its video at the source's path (adlib.scene3d_video_path).

    Called once per build, with the MAIN edit and its words.json, before the first render stage: the
    build holds no render turn or queue seat then, so the render's own turns cannot wait behind this
    build (a seat held between two render stages would block a younger long job: BuildTurns). Hooks
    reuse the same video, which reaches the last frame any version shows (scene3d_versions; every hook
    is checked like the main edit, plus scene3d_hook_check). The render's output is untrusted process
    output: its manifest must name this profile and range, its SHA-256 must match the file and ffprobe
    must count the frames."""
    done = []
    versions = scene3d_versions(ed)
    for sid, s in ed.sources.items():
        if s.kind != "scene3d" or not any(scene3d_uses(v, sid) for v in versions):
            continue
        scene = resolve_scene3d(ed, sid)
        end = 0
        for v in versions:
            if v is not ed:
                scene3d_hook_check(ed, v, sid, scene)
            if scene3d_uses(v, sid):
                end = max(end, scene3d_frames(v, sid, scene))
                _scene3d_auto_mattes(v, sid, scene)
        cmd = scene3d_command(ed, sid, end, words if words is not None and words.is_file() else None)
        adlib.log(f"source {sid}: cena {s.scene3d['document'].name}, perfil {s.scene3d['profile']}, quadros 0-{end}")
        adopt_old_video(s.path)
        env = dict(os.environ)
        if media_cache.root() != media_cache.DEFAULT_DIR:
            # only an explicit folder is passed on: naming the default one would turn off the old cache
            # folders in the render (media_cache.legacy_roots), and the room would miss an old matte
            env[media_cache.ENV] = str(media_cache.root())
        _run_scene3d(cmd, env)
        stem = f"{s.scene3d['document'].stem}-{s.scene3d['profile']}" + ("" if end == scene.total_frames else f"-0-{end}")
        mp4 = scene3d_render_dir(s) / f"{stem}.mp4"
        try:
            manifest = json.loads(mp4.with_suffix(".json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise RuntimeError(f"sources.{sid}: scene3d manifest unreadable next to {mp4}: {e}") from None
        prof = manifest.get("profile") or {}
        if (manifest.get("schema") != SCENE3D_RESULT_SCHEMA or prof.get("id") != s.scene3d["profile"]
                or prof.get("range") != [0, end] or Path(str(manifest.get("mp4"))).resolve() != mp4.resolve()):
            raise RuntimeError(f"sources.{sid}: the scene3d manifest {mp4.with_suffix('.json')} does not describe "
                               f"profile {s.scene3d['profile']} frames 0-{end}")
        if manifest.get("cleanPlate"):       # the room without the person's shadow and card: a working image
            raise RuntimeError(f"sources.{sid}: {mp4} é uma prancha limpa (--clean-plate), nunca fonte do anúncio")
        digest = hashlib.sha256(mp4.read_bytes()).hexdigest()
        if digest != manifest.get("sha256"):
            raise RuntimeError(f"sources.{sid}: {mp4} does not match the SHA-256 of its manifest")
        frames = count_frames(mp4)
        if frames != end:
            raise RuntimeError(f"sources.{sid}: {mp4} has {frames} frames, expected {end}")
        current = hashlib.sha256(s.path.read_bytes()).hexdigest() if s.path.is_file() else None
        if current != digest:
            # replaced only when the pixels changed, so an unchanged room keeps the base receipt's stamp
            s.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = media_cache.temp_for(s.path)
            try:
                shutil.copyfile(mp4, tmp)
                os.replace(tmp, s.path)
            finally:
                tmp.unlink(missing_ok=True)
        write_json(s.path.with_suffix(".render.json"), {**manifest, "source": sid, "edit": str(ed.path)})
        rendered = [c.get("take") or c.get("room") for c in manifest.get("chunks", []) if not c.get("cached")]
        adlib.log(f"source {sid}: sala -> {s.path} ({'refeitos: ' + ', '.join(rendered) if rendered else 'tudo do cache'}"
                  f"{'' if current != digest else ', vídeo igual ao anterior'})")
        done.append({"source": sid, "frames": end, "sha256": digest, "rendered": rendered,
                     "profile": s.scene3d["profile"], "credits": scene3d_credits(scene)})
    return done


def scene3d_credits(scene) -> list[dict]:
    """Credits of the CC BY assets the room shows (scene3d/library/credits.py), from the scene the build
    itself validated: never read back from the render's output, which is untrusted process output."""
    _scene3d_lib()                       # puts the repository root on sys.path
    from scene3d.library.credits import credit_entries, scene_asset_ids
    return credit_entries(scene.library, scene_asset_ids(scene))


def write_scene3d_credits(ed: adlib.Edit, delivery: Path, done: list[dict]) -> Path | None:
    """`<delivery>.creditos.txt` next to the ad when its rooms use CC BY assets (decision of the user,
    19/12/2026: the credit goes in the post's description). The file is ready to paste; publishing stays
    the user's. Deliveries get new names, so each one gets its own credits file. A delivery at N7 warns."""
    _scene3d_lib()                       # puts the repository root on sys.path
    from scene3d.library.credits import write_credits
    entries, seen = [], set()
    for d in done or []:
        for e in d.get("credits") or []:
            if e["asset"] not in seen:
                seen.add(e["asset"])
                entries.append(e)
    if not entries:
        return None
    path = write_credits(delivery.with_name(delivery.stem + ".creditos.txt"), entries)
    level = "entrega N7" if any(d.get("profile") == "N7" for d in done) else "rascunho"
    adlib.log(f"! crédito pendente ({level}): {len(entries)} asset(s) CC BY na sala; cole {path} na descrição do post")
    return path


def scene3d_status(ed: adlib.Edit) -> list[dict]:
    """build.py --plan: what the build would do for each scene3d source, without rendering. Only the
    Cenário 3D's render knows whether its per-take cache still holds every chunk, so a source whose
    video exists is reported as «check» (the render is asked again and reuses its cache)."""
    out = []
    for sid, s in ed.sources.items():
        if s.kind != "scene3d" or not scene3d_uses(ed, sid):
            continue
        if not s.path.is_file():
            out.append({"source": sid, "status": "render", "file": str(s.path), "why": "sala ainda não renderizada"})
        else:
            out.append({"source": sid, "status": "check", "file": str(s.path),
                        "why": "o render do Cenário 3D confere o cache por take (só refaz o take que mudou)"})
    return out


def stage_overlay_data(ed: adlib.Edit, ov: Path) -> None:
    """overlay.data (2026-12-10): overlay/data.js with window.DATA (the JSON files by name) and
    window.DATA_TAKES (pagetext.page_takes), loaded right before engine.js. Only edits with the field get the
    file and the script tag; template/scenes/page.js (Scenes.page, pageAt) reads them."""
    import pagetext
    data = pagetext.load_pages(ed)
    if not data:
        # an overlay folder reused after removing overlay.data must hash like a fresh one (stage_fit_safe)
        (ov / "data.js").unlink(missing_ok=True)
        return
    for name, doc in data.items():
        if pagetext.is_page(doc) and name not in ed.sources:
            adlib.log(f"! overlay.data.{name}: a site scroll named after no source; pageAt only follows a page "
                      f"named after the source of the take (sources: {', '.join(ed.sources)})")
    takes = pagetext.page_takes(ed, data)
    (ov / "data.js").write_text(
        "window.DATA = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n" +
        "window.DATA_TAKES = " + json.dumps(takes, ensure_ascii=False, indent=1) + ";\n", encoding="utf-8")
    page = ov / "overlay.html"
    html = page.read_text(encoding="utf-8")
    if DATA_SCRIPT not in html:
        anchor = '<script src="engine.js"></script>'
        if anchor not in html:
            raise RuntimeError("overlay.html has no engine.js script tag to load data.js before")
        page.write_text(html.replace(anchor, DATA_SCRIPT + "\n" + anchor, 1), encoding="utf-8")
    pages = sorted({t["page"] for t in takes.values()})
    adlib.log(f"overlay data: {', '.join(data)}" + (f" · páginas: {', '.join(pages)} em {', '.join(takes)}" if takes else ""))


def stage_overlay(ed: adlib.Edit, work: Path, fit_captions: bool = True):
    """`fit_captions=False` (build.py --plan) skips captions.fitSafe, which measures in the browser."""
    d = ed.data
    ov = work / "overlay"; ov.mkdir(exist_ok=True)
    # copy the whole template folder (overlay.html, engine.js and any subfolder such as scenes/), so
    # template additions reach the renderer without touching this stage
    shutil.copytree(adlib.MODULE_DIR / "template", ov, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__"))
    brand_dir = adlib.BRANDS_DIR / d["brand"]
    b = json.loads((brand_dir / "brand.json").read_text(encoding="utf-8"))
    logo = stage_logos(ed, brand_dir, b["logos"], ov)
    font = brand_dir / b["font"]["file"]
    shutil.copy2(font, ov / font.name)
    colors = apply_color_overrides(b["colors"], d.get("colors"))
    (ov / "brand.css").write_text(brand_css(colors, font.name) + (LOGO_VARIANT_CSS if logo != LOGO_DEFAULT else "")
                                  + adlib.scene_shape_css(d.get("scenes")), encoding="utf-8")
    text = ((d.get("scenes") or {}).get("shape") or {}).get("text", 1)
    if not adlib.SCENE_TEXT_EASY[0] <= text <= adlib.SCENE_TEXT_EASY[1]:
        adlib.log(f"! scenes.shape.text {text:g}: confira os textos na prévia; a esteira, o fluxograma e o que tem altura fixa não crescem com a letra")
    for f in ("timing.js", "captions.js"):
        shutil.copy2(work / f, ov / f)
    refresh_picture_timing(ed, ov / "timing.js")
    import capstyle
    if capstyle.hidden_takes(ed):
        # takes[].caption.hide: the hidden takes' groups leave overlay/captions.js (the words stage's
        # file keeps them, with the timing), so engine.js draws no caption there
        import safearea
        adlib.write_js(ov / "captions.js", "CAPS", capstyle.drop_hidden(ed, safearea.read_caps(ov / "captions.js")))
    if capstyle.has_styles(ed):
        # captions.style / takes[].caption (capstyle.py): each group gets its take's style as `s`.
        # Only overlay/captions.js changes, so moving a caption needs --stages overlay (no words, no
        # Whisper queue) and edits without the fields keep the words stage's file byte for byte.
        # Before captions.fitSafe, so the fit measures the groups where they are drawn.
        import safearea
        for note in capstyle.reading_notes(ed):
            adlib.log(f"! {note}")
        adlib.write_js(ov / "captions.js", "CAPS", capstyle.apply_to_caps(ed, safearea.read_caps(ov / "captions.js")))
    # window.HOOK: {id, title} of a hook version (engine.js uses title for the opening headline and
    # timelines may branch on HOOK.id); {id: null, title: null} for the main version
    adlib.write_js(ov / "hook.js", "HOOK", {"id": (ed.hook or {}).get("id"), "title": (ed.hook or {}).get("title")})
    o = d["overlay"]
    shutil.copy2(ed.rel(o["timeline"]), ov / "timeline.js")
    scene_html = None
    for key, name in (("html", "scene.html"), ("css", "scene.css")):
        if o.get(key):
            src = ed.rel(o[key])
            if not src.is_file():
                raise FileNotFoundError(f"overlay.{key}: {src} not found")
            shutil.copy2(src, ov / name)
            if key == "html":
                scene_html = src.read_text(encoding="utf-8")
    if scene_html is not None or o.get("css"):
        page = ov / "overlay.html"
        page.write_text(inject_scene(page.read_text(encoding="utf-8"), scene_html, bool(o.get("css"))), encoding="utf-8")
    stage_overlay_data(ed, ov)
    if stage_fit_safe(ed, ov):
        adlib.log("scenes.fitSafe: os cards da biblioteca de Scenes ficam na área segura dos destinos")
    if fit_captions and (d.get("captions") or {}).get("fitSafe") is True:
        # Opt-in only: without captions.fitSafe the caption groups (and every approved render) stay
        # exactly as the words stage wrote them; preview/review then only warn and suggest the break.
        # The fit measures the groups in this very page (renderer/capfit.js) and rewrites only
        # overlay/captions.js, so the frames receipt sees the change.
        import safearea
        for line in safearea.fit_overlay_captions(ed, work):
            adlib.log(line)
    adlib.log(f"overlay folder ready: {ov}")


# ------------------------------------------------------------------ base plate

def take_source(k: adlib.Take) -> str:
    """Raw file of a take (v1: the single `source`; v2: sources[takes[].source].file)."""
    if k.source_path is None:
        raise ValueError(f"take {k.id}: edit.json has no source for it (v1 needs `source`)")
    return str(k.source_path)


def take_picture(k: adlib.Take) -> str:
    """Raw file the take's IMAGE is cut from: takes[].picture.source when the take is a cutaway,
    else the take's own source. Audio, words and captions always come from take_source()."""
    if k.picture:
        if k.video_path is None:
            raise ValueError(f"take {k.id}: picture source {k.picture['source']} has no file")
        return str(k.video_path)
    return take_source(k)


# v2 source normalization (contract clipforge.vertical-ad-edit v2): every raw file becomes a
# 1080-px-wide plate at the output fps BEFORE frame.scale/crop, so frame.scale means the same thing
# for a 1080x1920@30 take and a 2160x3840@60 one (the 4K60 Cygana take needed scale 0.65 in v1).
# Order: fps first (a 60 fps source is halved before any per-pixel work), then the downscale, then
# the HDR tonemap, which runs in float RGB and would cost 4x on a 4K plate. For a 1080-wide source
# the scale is a pass-through and fps only selects whole frames, so the pixels equal v1's.
# Rotation needs no filter: FFmpeg autorotates on decode (iPhone 1920x1080 at -90 deg -> 1080x1920).
NORMALIZE_WIDTH = 1080


def normalize_filters(fps: int) -> list[str]:
    return [f"fps={fps}", f"scale={NORMALIZE_WIDTH}:-2:flags=lanczos"]


def normalized_size(width: int, height: int) -> tuple[int, int]:
    """Size after normalize_filters for a decoded (rotation applied) width x height; -2 rounds the
    height to an even number the way the scale filter does."""
    h = int(round(height * NORMALIZE_WIDTH / width / 2.0)) * 2
    return NORMALIZE_WIDTH, h


def wants_tonemap(tonemap: str, hdr) -> bool:
    """`hdr` is a bool or a zero-argument callable (probing is skipped when tonemap is on/off)."""
    return tonemap == "on" or (tonemap == "auto" and (hdr() if callable(hdr) else hdr))


FREEZE_LOOP = "loop=loop=-1:size=1:start=0"


def take_video_filter(ed: adlib.Edit, k: adlib.Take, tonemap: bool, *, grade=None, colour: adcolor.Colour | None = None) -> str:
    """The -vf of one take's plate. v1 keeps the exact graph it always had (tests compare it byte
    for byte with the approved deliveries); v2 prepends the source normalization and uses the take's
    effective frame (global frame overridden field by field by takes[].frame). `colour`: the choice of
    adcolor.plate, when the caller already made it for other frames of the ad."""
    colour = colour or adcolor.plate(ed, k, tonemap, grade=grade)
    return ",".join(_reframe_filters(ed, k, colour) + _finish_filters(ed, k, colour))


def _reframe_filters(ed: adlib.Edit, k: adlib.Take, colour: adcolor.Colour) -> list[str]:
    """The take's image in ordinary colour, cut to 1080x1920."""
    fr = k.frame
    scale, cx, cy = float(fr["scale"]), int(fr["cropX"]), int(fr["cropY"])
    # v1: the source is decoded with its rotation applied (1080x1920 for the iPhone take) and
    # frame.scale is relative to that decoded size
    return ((normalize_filters(ed.fps) if ed.version >= 2 else []) + ([colour.under] if colour.under else [])
            + [f"scale=iw*{scale}:ih*{scale}:flags=lanczos", f"crop=1080:1920:{cx}:{cy}"])


def _finish_filters(ed: adlib.Edit, k: adlib.Take, colour: adcolor.Colour) -> list[str]:
    """What acts on the finished frame, the look first."""
    # a held picture under a colour that moves is repeated before the colour, not after it
    vf = ([FREEZE_LOOP] if colour.moving and k.video_freeze else []) + [colour.look, "unsharp=5:5:0.4"]
    if ed.version < 2:
        vf.append(f"fps={ed.fps}")
    if abs(k.zoom - 1.0) > 1e-3:
        fx, fy = k.frame["face"]
        # punch-in centred on the take's face so the face stays put while the frame changes size
        w, h = int(round(1080 * k.zoom / 2) * 2), int(round(1920 * k.zoom / 2) * 2)
        vf += [f"scale={w}:{h}:flags=lanczos", f"crop=1080:1920:{int(fx * k.zoom - fx)}:{int(fy * k.zoom - fy)}"]
    return vf + ["setsar=1"]


# ------------------------------------------------------------------ takes[].redact

# Strong enough that text and icons of a phone or console screen cannot be read: three box passes
# of radius 40 approximate a Gaussian of sigma ~40 px. The chroma planes of yuv420p are half size,
# hence half the radius (boxblur rejects a chroma radius above half the chroma plane).
REDACT_BLUR = "boxblur=luma_radius=40:luma_power=3:chroma_radius=20:chroma_power=3"
REDACT_FILL_FALLBACK = "#000000"


def redact_fill_color(ed: adlib.Edit) -> str:
    """Default colour of a `fill` region: the kit's dark background (`bg`, after edit `colors`
    overrides), else black. Read here because the plate stage does not otherwise load the kit."""
    try:
        kit = json.loads((adlib.BRANDS_DIR / ed.data["brand"] / "brand.json").read_text(encoding="utf-8"))
        colors = {**kit.get("colors", {}), **(ed.data.get("colors") or {})}
    except (OSError, KeyError, TypeError, ValueError):
        return REDACT_FILL_FALLBACK
    bg = colors.get("bg")
    return bg if isinstance(bg, str) and adlib.HEX_COLOR.match(bg) else REDACT_FILL_FALLBACK


def _keyed_expr(keys: list[dict], value, lead_frames: int, fps: int) -> str:
    """FFmpeg expression of a keyframed value in the plate time `t` (redact_filter restarts it at 0 on
    the plate's first frame, so frame n is at t = n / fps and shows take time t - lead_frames / fps):
    the first key before it, linear between keys, the last key after it, i.e. adlib.redact_box_at.
    A flat sum of gated segments instead of nested if(): it stays shallow for 120 keys, and since the
    function is continuous a frame exactly on a key boundary gets the same value from either side."""
    pts = [(lead_frames / fps + k["at"], value(k["box"])) for k in keys]
    if len(pts) == 1:
        return f"{pts[0][1]:.3f}"
    terms = [f"lt(t,{pts[0][0]:.6f})*{pts[0][1]:.3f}"]
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        terms.append(f"gte(t,{t0:.6f})*lt(t,{t1:.6f})*({v0:.3f}+({v1 - v0:.4f})*(t-{t0:.6f})/{t1 - t0:.6f})")
    terms.append(f"gte(t,{pts[-1][0]:.6f})*{pts[-1][1]:.3f}")
    return "round(" + "+".join(terms) + ")"


def redact_filter(k: adlib.Take, lead_frames: int, fps: int, fill: str = REDACT_FILL_FALLBACK) -> str:
    """Filtergraph appended to a plate's -vf (after its last filter, so it acts on the 1080x1920
    output frame) that hides every takes[].redact region, or "" when the take has none.

    FFmpeg's crop and drawbox evaluate w/h once, so a box that changes size cannot be cut out
    directly. Each region instead builds a grey mask per frame from three overlays whose x/y are
    per-frame expressions (eval=frame): white from (x0, y0) to the bottom-right corner, then black
    from x1 to the right and from y1 down, leaving white exactly on [x0, x1) x [y0, y1). The blurred
    (or filled) copy of the plate gets that mask as alpha and is overlaid on the plate, so pixels
    outside the box are the plate's own (alpha 0) and the box can move and resize freely.

    Timing: overlay's `n` is not a stable frame index (FFmpeg 9.1 evaluates it 1-based behind
    framesync, one frame ahead of the docs), and a plate's own timestamps need not start at 0 (the
    freeze loop, an input seek), so the graph first restamps the plate as setpts=N/(fps*TB) and the
    expressions read `t`. Every branch comes from that one restamped stream, so the overlays and
    alphamerge pair the same frames."""
    if not k.redact:
        return ""
    graph = []
    for i, r in enumerate(k.redact):
        # the first region continues the plate's chain, restamped (see Timing above)
        src = f"setpts=N/({fps}*TB)," if i == 0 else f"[rdp{i}]"
        nxt = "" if i == len(k.redact) - 1 else f"[rdp{i + 1}]"
        keys = r["keys"]
        x0 = _keyed_expr(keys, lambda b: b[0], lead_frames, fps)
        y0 = _keyed_expr(keys, lambda b: b[1], lead_frames, fps)
        x1 = _keyed_expr(keys, lambda b: b[0] + b[2], lead_frames, fps)
        y1 = _keyed_expr(keys, lambda b: b[1] + b[3], lead_frames, fps)
        layer = REDACT_BLUR if r["mode"] == "blur" else \
            f"drawbox=x=0:y=0:w=iw:h=ih:color=0x{r.get('color', fill).lstrip('#')}:t=fill"
        graph += [
            f"{src}split=3[rdb{i}][rdl{i}][rdm{i}]",
            f"[rdl{i}]{layer}[rdL{i}]",
            f"[rdm{i}]format=gray,lut=c0=0,split=4[rdk{i}][rdw{i}][rdx{i}][rdy{i}]",
            f"[rdw{i}]lut=c0=255[rdW{i}]",
            f"[rdk{i}][rdW{i}]overlay=x='{x0}':y='{y0}':eval=frame:format=yuv444[rdma{i}]",
            f"[rdma{i}][rdx{i}]overlay=x='{x1}':y=0:eval=frame:format=yuv444[rdmb{i}]",
            f"[rdmb{i}][rdy{i}]overlay=x=0:y='{y1}':eval=frame:format=yuv444,format=gray[rdM{i}]",
            f"[rdL{i}][rdM{i}]alphamerge[rdA{i}]",
            f"[rdb{i}][rdA{i}]overlay=x=0:y=0{nxt}",
        ]
    return ";".join(graph)


# ------------------------------------------------------------------ takes[].layers

LAYER_PLATE_VERSION = "layers-v1"
CONTACT_SHADOW_SCALE = 3             # the soft shadow is computed at 1/3 of the output frame and scaled up


def take_filter_parts(ed: adlib.Edit, k: adlib.Take, tonemap: bool, colour: adcolor.Colour | None = None) -> tuple[list[str], list[str]]:
    """take_video_filter of a v2 take split where the layers go: `pre` normalizes, tonemaps, scales
    and crops the take's image to 1080x1920; `post` is the grade, the sharpening and the punch-in.
    The layers are composed between them, so the take's `grade` (vignette included) and zoom act on
    the whole composite, as they did on the hand-made Cygana plates of 07/12."""
    colour = colour or adcolor.plate(ed, k, tonemap, split=True)
    return _reframe_filters(ed, k, colour), ",".join(_finish_filters(ed, k, colour)).split(",")


def _smooth_edge(d: str, f: int) -> str:
    # smoothstep of the distance to an edge over `f` px (plate.py of 08/12: a hand leaving the iPhone
    # frame faded out instead of ending in a straight line)
    u = f"min(1,({d})/{f})"
    return f"pow({u},2)*(3-2*{u})"


def feather_edges(layer: dict, size: tuple[int, int], shown: tuple[int, int]) -> dict:
    """Feather px per edge of the layer's SOURCE frame (`size`). A number fades the edges that fall
    inside the output frame (x, y and the scaled size `shown`); an edge on or past the frame border
    is cut by the frame anyway. An object names the edges itself."""
    f = layer["feather"]
    if isinstance(f, dict):
        return dict(f)
    if not f:
        return {e: 0 for e in adlib.LAYER_FEATHER_EDGES}
    x, y = layer["x"], layer["y"]
    w, h = shown
    inside = {"left": x > 0, "right": x + w < adlib.OUTPUT_W, "top": y > 0, "bottom": y + h < adlib.OUTPUT_H}
    return {e: (f if inside[e] else 0) for e in adlib.LAYER_FEATHER_EDGES}


def feather_mask(edges: dict, size: tuple[int, int], fps: int, label: str) -> str | None:
    """A looped grey mask (one frame computed by geq, then repeated) that fades the given edges,
    or None when nothing is feathered."""
    w, h = size
    dist = {"left": "X", "right": "W-1-X", "top": "Y", "bottom": "H-1-Y"}
    terms = [_smooth_edge(dist[e], px) for e, px in edges.items() if px > 0]
    if not terms:
        return None
    return (f"color=c=white:s={w}x{h}:r={fps},format=gray,trim=end_frame=1,"
            f"geq=lum='255*{'*'.join(terms)}',loop=loop=-1:size=1:start=0[{label}]")


class LayerPlan:
    """How one takes[].layers entry enters a plate: its FFmpeg inputs (with placeholders for files
    that may not exist yet), the filter chain ending in [L<i>], and the identity used in the cache
    key (content ids, never paths). resolve() produces the files (an automatic matte runs here, only
    on a plate cache miss) and returns placeholder -> path."""

    def __init__(self, ed: adlib.Edit, k: adlib.Take, i: int, layer: dict, frames: int, lead: int, first_input: int,
                 contact: dict | None = None, light: "scene_light.PersonLight | None" = None,
                 move: "scene_move.LayerMove | None" = None):
        self.i, self.layer, self.fps = i, layer, ed.fps
        self.move = move                     # how she grows with the push-in of the room, or None
        self.contact = contact               # contact_shadow.settings of a person over a room, or None
        self.light = light                   # how lit the room leaves her, frame by frame, or None
        src = ed.sources[layer["source"]]
        if not src.path.is_file():
            raise FileNotFoundError(f"take {k.id}: layers[{i}].source {layer['source']}: {src.path} not found")
        self.src = src.path
        # first frame of the layer = the take's first plate frame (the intro lead of the first take
        # included); before the file start the first frame is held (tpad)
        s0 = layer["start"] - lead / ed.fps
        self.pad = max(0, math.ceil(-s0 * ed.fps - 1e-6))
        self.seek = s0 + self.pad / ed.fps
        self.frames = frames - self.pad
        if self.frames < 1:
            raise ValueError(f"take {k.id}: layers[{i}] começa antes do arquivo {src.id} pela duração inteira do trecho")
        probe = adlib.probe_source(str(self.src))
        self.hdr = wants_tonemap(src.tonemap, probe["hdr"])
        self.colour = adcolor.layer(ed, src, self.hdr, f"cam{i}")
        self.matte = layer["matte"]
        self.folder = None
        if self.matte and self.matte != "auto":
            import matte as mattelib
            self.folder = mattelib.read_matte_folder(ed.rel(self.matte))
            info = self.folder["info"]
            if int(info["fps"]) != ed.fps:
                raise ValueError(f"take {k.id}: layers[{i}].matte tem {info['fps']} qps, o edit {ed.fps}")
            same = Path(str(info.get("source", ""))).resolve() == self.src.resolve() if info.get("source") else False
            if not same and info.get("sourceId") != media_cache.source_id(self.src):
                raise ValueError(f"take {k.id}: layers[{i}].matte foi recortado de {info.get('source')}, não de {self.src}")
            if (info.get("conversion") or "") != self.colour.convert:
                raise ValueError(f"take {k.id}: layers[{i}].matte foi feito com outra conversão da gravação, e a pessoa sairia com cor diferente "
                                 f"da tomada. Refaça a pasta com matte.py --edit {ed.path.name}, ou use \"matte\": \"auto\"")
            self.offset = int(round((self.seek - float(info["start"])) * ed.fps))
            if self.offset < 0 or self.offset + self.frames > int(info["frames"]):
                have = (float(info["start"]), float(info["start"]) + int(info["frames"]) / ed.fps)
                raise ValueError(f"take {k.id}: layers[{i}].matte cobre {have[0]:.2f}-{have[1]:.2f} s de {src.id}; "
                                 f"a camada pede {self.seek:.2f}-{self.seek + self.frames / ed.fps:.2f} s")
            self.size = (int(info.get("width") or 0), int(info.get("height") or 0))
            if not all(self.size):
                p = adlib.probe_source(str(self.folder["fgr"]))
                self.size = (p["width"], p["height"])
        else:
            self.size = normalized_size(probe["width"], probe["height"])
        sc = layer["scale"]
        self.shown = (max(2, int(round(self.size[0] * sc / 2)) * 2), max(2, int(round(self.size[1] * sc / 2)) * 2))
        x, y = layer["x"], layer["y"]
        if x + self.shown[0] <= 0 or y + self.shown[1] <= 0:
            raise ValueError(f"take {k.id}: layers[{i}] em ({x}, {y}) com {self.shown[0]}x{self.shown[1]} px fica fora do quadro")
        self.first_input = first_input
        self.token = {"fgr": f"<layer{i}.fgr>", "pha": f"<layer{i}.pha>", "src": f"<layer{i}.source>",
                      "contact": f"<layer{i}.contact>", "light": f"<layer{i}.light>"}

    @property
    def at(self) -> tuple[int, int]:
        """Where [L<i>] goes on the frame: a layer that moves with the camera already fills it."""
        return (0, 0) if self.move else (self.layer["x"], self.layer["y"])

    @property
    def inputs(self) -> list[str]:
        if self.matte:
            return ["-i", self.token["fgr"], "-i", self.token["pha"], *(["-i", self.token["contact"]] if self.contact else []),
                    *(self.light.inputs(self.token["light"], self.fps) if self.light else [])]
        return ["-ss", f"{self.seek:.4f}", "-i", self.token["src"]]

    def chain(self) -> str:
        i, n, fps = self.i, self.frames, self.fps
        w, h = self.size
        tail = (f"tpad=start={self.pad}:start_mode=clone," if self.pad else "")
        mask = feather_mask(feather_edges(self.layer, self.size, self.shown), self.size, fps, f"lm{i}")
        scale = f"scale={self.shown[0]}:{self.shown[1]}:flags=lanczos"
        if not self.matte:
            src = (f"[{self.first_input}:v]{','.join(normalize_filters(fps))}"
                   f"{',' + self.colour.under if self.colour.under else ''},scale={w}:{h}:flags=lanczos,"
                   f"trim=end_frame={n},setpts=PTS-STARTPTS,{tail}format=yuv444p")
            if mask is None:
                return f"{src},{scale}[L{i}]"
            return f"{mask};{src}[ls{i}];[ls{i}][lm{i}]alphamerge,{scale}[L{i}]"
        cut = (f"trim=start_frame={self.offset}:end_frame={self.offset + n}," if self.folder else f"trim=end_frame={n},")
        f_in, p_in = self.first_input, self.first_input + 1
        parts = [f"[{f_in}:v]{cut}setpts=PTS-STARTPTS,{tail}format=yuv444p,scale={w}:{h}[l{'n' if self.light else 'f'}{i}]"]
        if self.light:
            parts.append(scene_light.chain(f"ln{i}", p_in + (2 if self.contact else 1), (w, h), f"lf{i}"))
        alpha = f"[{p_in}:v]{cut}setpts=PTS-STARTPTS,{tail}format=gray,scale={w}:{h}"
        if self.layer["alpha"]:
            lo, hi = self.layer["alpha"]
            alpha += f",lut=c0='clip((val-{lo})*255/{hi - lo},0,255)'"
        if mask is None:
            parts.append(f"{alpha}[la{i}]")
        else:
            parts += [mask, f"{alpha}[lp{i}]", f"[lp{i}][lm{i}]blend=all_mode=multiply:shortest=1[la{i}]"]
        move = (f",{scene_move.full_frame(self.shown, self.layer['x'], self.layer['y'])},{self.move.filter()}" if self.move else "")
        parts.append(f"[lf{i}][la{i}]alphamerge,format=yuva444p,{scale}{move}[L{i}]")
        return ";".join(parts)

    def contact_chain(self) -> str:
        """[S<i>]: the black layer of the contact shadow, in output coordinates and already padded."""
        i = self.i
        return (f"[{self.first_input + 2}:v]setpts=PTS-STARTPTS,format=gray,"
                f"scale={adlib.OUTPUT_W}:{adlib.OUTPUT_H}:flags=bicubic,split[sa{i}][sb{i}];"
                f"[sa{i}]lut=c0=0,format=yuv444p[sc{i}];[sc{i}][sb{i}]alphamerge,format=yuva444p"
                f"{',' + self.move.filter() if self.move else ''}[S{i}]")

    def contact_identity(self) -> list:
        """What decides the shadow's pixels: the matte, its place on the frame and the settings."""
        matte = self.matte_key()[1] if not self.folder else media_cache.source_id(self.folder["pha"])
        return ["contact", contact_shadow.VERSION, CONTACT_SHADOW_SCALE, matte, self.offset if self.folder else 0, self.frames,
                self.pad, self.shown, self.layer["x"], self.layer["y"], self.layer["alpha"], self.fps, self.contact,
                *([self.light.identity()] if self.light else [])]

    def contact_video(self, pha: Path) -> Path:
        """The shadow of every plate frame of the layer (grey, lossless), in the shared cache."""
        if self.light:
            self.light.check()
        key = input_key("contact-shadow", tool_stamp("ffmpeg"), self.contact_identity())
        cached = media_cache.entry("shadows", media_cache.source_id(self.src), key, ".mkv")
        if media_cache.has_file(cached):
            return cached
        s = CONTACT_SHADOW_SCALE
        w, h = adlib.OUTPUT_W // s, adlib.OUTPUT_H // s
        lw, lh = max(1, round(self.shown[0] / s)), max(1, round(self.shown[1] / s))
        x, y = round(self.layer["x"] / s), round(self.layer["y"] / s)
        start = self.offset if self.folder else 0
        xa, xb, ya, yb = max(0, x), min(w, x + lw), max(0, y), min(h, y + lh)
        tmp = media_cache.temp_for(cached)
        read = write = None
        try:
            read = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(pha), "-vf",
                                     f"trim=start_frame={start}:end_frame={start + self.frames},setpts=PTS-STARTPTS,"
                                     f"format=gray,scale={lw}:{lh}:flags=area", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                                    stdout=subprocess.PIPE)
            write = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}",
                                      "-r", str(self.fps), "-i", "-", "-c:v", "ffv1", "-pix_fmt", "gray", str(tmp)],
                                     stdin=subprocess.PIPE)
            for n in range(self.frames):
                raw = read.stdout.read(lw * lh)
                if len(raw) != lw * lh:
                    raise RuntimeError(f"recorte {pha}: {n} quadros lidos, esperados {self.frames}")
                a = np.frombuffer(raw, np.uint8).reshape(lh, lw).astype(np.float32)
                if self.layer["alpha"]:
                    lo, hi = self.layer["alpha"]
                    a = np.clip((a - lo) * 255.0 / (hi - lo), 0, 255)
                full = np.zeros((h, w), np.float32)
                if xa < xb and ya < yb:
                    full[ya:yb, xa:xb] = a[ya - y:yb - y, xa - x:xb - x] / 255.0
                dark = contact_shadow.shadow(full, **self.contact, floor=yb)
                if self.light:                                # no light, no shadow
                    dark = dark * scene_light.luma(self.light.gains[self.pad + n])
                img = (dark * 255 + 0.5).astype(np.uint8).tobytes()
                write.stdin.write(img * (1 + (self.pad if n == 0 else 0)))       # the first frame held, as in chain()
            write.stdin.close()
            if write.wait() != 0:
                raise RuntimeError("não consegui gravar a sombra de contato (ffmpeg)")
            return media_cache.publish(tmp, cached)
        finally:
            for p in (read, write):
                if p is not None:
                    if p.poll() is None:
                        p.kill()
                    p.wait()
                    for pipe in (p.stdin, p.stdout):
                        if pipe is not None:
                            try:
                                pipe.close()
                            except OSError:
                                pass                      # FFmpeg already gone: its error is the one raised
            tmp.unlink(missing_ok=True)

    def identity(self, k: adlib.Take) -> list:
        if not self.matte:
            return ["source", media_cache.source_id(self.src)]
        if self.folder:
            return ["folder", media_cache.source_id(self.folder["fgr"]), media_cache.source_id(self.folder["pha"])]
        return ["auto", self.matte_key()[1]]

    def matte_key(self) -> tuple:
        """matte.matte_key of an "auto" layer: the request resolve() makes."""
        import matte as mattelib
        return mattelib.matte_key(self.src, self.seek, self.frames, **self._matte_request())

    def _matte_request(self) -> dict:
        return {"fps": self.fps, "tonemap": self.hdr, "warmup": self.layer["warmup"],
                **({"convert": self.colour.convert} if self.colour.convert else {})}

    def resolve(self, folder: Path | None = None) -> dict:
        """`folder`: where the gains of the room's light are written. Without it (before the room is
        rendered, so nothing is measured yet) only what comes from the recording is made."""
        if not self.matte:
            return {self.token["src"]: str(self.src)}
        if self.folder:
            r = self.folder
        else:
            import matte as mattelib
            r = mattelib.matte_frames(self.src, self.seek, self.frames, **self._matte_request())
        files = {self.token["fgr"]: str(r["fgr"]), self.token["pha"]: str(r["pha"])}
        if self.contact and (folder or not self.light):
            files[self.token["contact"]] = str(self.contact_video(Path(r["pha"])))
        if self.light and folder:
            files[self.token["light"]] = str(self.light.write(folder / f"luz_{self.light.take}_{self.i}.rgb"))
        return files


def take_contact_shadows(ed: adlib.Edit, k: adlib.Take) -> list[dict | None]:
    """contact_shadow.settings per takes[].layers entry. The switch is in the scene document of the room
    the take shows (`cast[].contactShadow`, docs/index.html#cenario-3d-pessoa): the n-th person of the
    take's room is its n-th layer with `matte`, as in scene3d/person/footage.py. Absent = no shadow, so
    the plates of the pieces made before the field keep their pixels and cache keys."""
    out: list[dict | None] = [None] * len(k.layers or [])
    src = ed.sources.get(k.video_source)
    if src is None or src.kind != "scene3d" or not any(layer["matte"] for layer in k.layers or []):
        return out
    document = src.scene3d["document"]
    try:
        rooms = json.loads(document.read_text(encoding="utf-8")).get("rooms") or []
        cast = next((r.get("cast") or [] for r in rooms if r.get("take") == k.id), [])
        people = [(p.get("mode", "layer"), p.get("contactShadow")) for p in cast]
    except (OSError, ValueError, AttributeError, TypeError):
        return out                                   # not a scene document: ensure_scene3d refuses it with the reason
    for i, (mode, value) in zip([i for i, layer in enumerate(k.layers) if layer["matte"]], people):
        if mode == "layer":
            out[i] = contact_shadow.settings(value, f"{document.name}: contactShadow do take {k.id}")
    return out


def layer_plans(ed: adlib.Edit, k: adlib.Take, frames: int, lead: int) -> list[LayerPlan]:
    plans, nxt = [], 1                    # input 0 is the take's image
    contact = take_contact_shadows(ed, k)
    lights = scene_light.take_lights(ed, k, frames, lead)
    moves = scene_move.take_moves(ed, k, lead)
    for i, layer in enumerate(k.layers or []):
        plans.append(LayerPlan(ed, k, i, layer, frames, lead, nxt, contact[i], lights[i], moves[i]))
        nxt += 2 + bool(contact[i]) + bool(lights[i]) if layer["matte"] else 1
    return plans


def layered_graph(ed: adlib.Edit, k: adlib.Take, tonemap: bool, plans: list[LayerPlan], redact_vf: str,
                  front: "scene_mask.SceneMask | None" = None, colour: adcolor.Colour | None = None) -> str:
    """-filter_complex of a plate with layers: [0:v] through `pre` (and the freeze loop), each layer
    overlaid at its x, y, then `post` and takes[].redact; the result is [v]. `front`: the room's own
    furniture goes back over the last cut-out person, under any plain layer above her; its mask is the input
    after the layers'."""
    colour = colour or adcolor.plate(ed, k, tonemap, split=True)
    held = dataclasses.replace(colour, moving=False)      # the picture is held below, before the layers
    pre, post = take_filter_parts(ed, k, tonemap, held)
    graph = [f"[0:v]{','.join(pre)}{',' + FREEZE_LOOP if k.video_freeze else ''},setpts=PTS-STARTPTS{',split[b0][room]' if front else '[b0]'}"]
    person = max((j for j, p in enumerate(plans) if p.matte), default=None) if front else None
    for j, p in enumerate(plans):
        graph.append(p.chain())
        if p.contact:                     # on the floor of the room, under the person
            graph.append(f"{p.contact_chain()};[b{j}][S{p.i}]overlay=x=0:y=0:format=yuv444[bs{j}]")
        graph.append(f"[b{'s' if p.contact else ''}{j}][L{p.i}]overlay=x={p.at[0]}:y={p.at[1]}:format=yuv444[{'p' if j == person else 'b'}{j + 1}]")
        if j == person:
            graph.append(scene_mask.merge_chain(f"p{j + 1}", "room", 1 + sum(p.inputs.count("-i") for p in plans), f"b{j + 1}"))
    tail = f"[b{len(plans)}]format=yuv420p,{','.join(post)}"
    graph.append(f"{tail},{redact_vf}[v]" if redact_vf else f"{tail}[v]")
    return ";".join(graph)


def check_v2_sources(ed: adlib.Edit) -> dict:
    """Probe every v2 source once: {source id: probe}. Fails before any encode when a file is
    missing or a take's crop does not fit its normalized, scaled plate (FFmpeg would only say
    'Invalid too big or non positive size')."""
    probes = {}
    for sid, s in ed.sources.items():
        if not any(k.video_source == sid for k in ed.takes):
            continue
        if not s.path.is_file():
            raise FileNotFoundError(f"sources.{sid}: {s.path} not found")
        p = probes[sid] = adlib.probe_source(str(s.path))
        nw, nh = normalized_size(p["width"], p["height"])
        adlib.log(f"source {sid}: {p['width']}x{p['height']} @ {p['fps']:.2f} fps{' HDR' if p['hdr'] else ''} -> {nw}x{nh} @ {ed.fps}")
        if p["audioStart"] is not None and abs(p["videoStart"] - p["audioStart"]) > 0.001:
            # both streams are cut at the same file time, so the file's own A/V sync is kept; a
            # gap here usually means a remuxed/concatenated file whose take times were measured
            # elsewhere (the Pixel concat started its video 0.0433 s late)
            adlib.log(f"! source {sid}: video starts at {p['videoStart']:.4f} s, audio at {p['audioStart']:.4f} s; "
                      "take times must be read in this file's timeline")
    for k in ed.takes:
        p = probes[k.video_source]           # the plate is cut from the picture source when there is one
        nw, nh = normalized_size(p["width"], p["height"])
        sc, cx, cy = float(k.frame["scale"]), int(k.frame["cropX"]), int(k.frame["cropY"])
        sw, sh = int(nw * sc), int(nh * sc)
        if cx + 1080 > sw or cy + 1920 > sh:
            raise ValueError(f"take {k.id}: crop 1080x1920 at ({cx},{cy}) does not fit the {sw}x{sh} plate "
                             f"(source {k.video_source} normalized to {nw}x{nh}, scale {sc}); raise frame.scale or lower cropX/cropY")
    return probes


def _link_or_copy(src: Path, dst: Path) -> None:
    if dst.exists():
        if src.samefile(dst):
            return
        dst.unlink()
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


RAMP_FPS = 240   # motion-interpolated frames per second a slow-motion ramp picks from
# Cache version of ramp plates (plate key). v1 plates were assembled with the concat demuxer
# (`duration 1/fps`, then fps=): the PNGs entered at 25 fps and fps= patched them back, repeating
# one frame and skipping another every ~6 (Cygana 08/12, also the fast end of Pixel R1). Bumping
# the version keeps those cached plates from being reused.
RAMP_PLATE_VERSION = "ramp-v2"
# showinfo line of one decoded frame: "n:   3 pts:   1536 pts_time:0.05 ..." (untrusted output)
_SHOWINFO_PTS = re.compile(r"\bn:\s*(\d+)\s+pts:\s*-?\d+\s+pts_time:\s*(-?\d+(?:\.\d*)?(?:[eE][-+]?\d+)?)")


def ramp_is_native(ramp: dict) -> bool:
    """A ramp that never goes below 1x (the fast hook easing down to 1x) picks native source frames:
    there is no motion to invent, and minterpolate at RAMP_FPS is by far the slowest part of a
    plate. Any slow part keeps the interpolation (a 0.08x ramp would hold each 60 fps frame 4x)."""
    return min(ramp["from"], ramp["to"]) >= 1.0


def _without_fps(vf: str, fps: int) -> str:
    """The plate filter without its output-rate fps= step, so the native frames (and their times)
    reach the frame picker. Splitting on commas and joining back keeps every other filter verbatim."""
    parts = vf.split(",")
    keep = [f for f in parts if f != f"fps={fps}"]
    if len(keep) != len(parts) - 1:
        raise RuntimeError(f"plate filter without a single fps={fps} step: {vf}")
    return ",".join(keep)


def nearest_frames(times: list[float], pts: list[float]) -> list[int]:
    """Index of the frame of `pts` (sorted seconds) nearest to each time."""
    out = []
    for t in times:
        i = bisect.bisect_left(pts, t)
        if i == len(pts) or (i > 0 and t - pts[i - 1] <= pts[i] - t):
            i -= 1
        out.append(max(0, i))
    return out


def _select_expr(indices: list[int]) -> str:
    """FFmpeg select expression true for the sorted, distinct frame numbers `indices`; runs of
    consecutive numbers become one between() (the ~1x tail of a ramp easing down)."""
    terms, i = [], 0
    while i < len(indices):
        j = i
        while j + 1 < len(indices) and indices[j + 1] == indices[j] + 1:
            j += 1
        terms.append(f"eq(n,{indices[i]})" if i == j else f"between(n,{indices[i]},{indices[j]})")
        i = j + 1
    return "+".join(terms)


def _sparse_native_frames(k: adlib.Take, vf: str, fps: int, times: list[float], cut: list[str],
                          tmp_dir: Path) -> tuple[list[Path], list[int]]:
    """(PNG per distinct picked frame, index into them per output frame) for a native ramp faster
    than RAMP_MAX_SPEED. The passthrough of the <= 4x path writes one 1080x1920 PNG per decoded
    frame: at 8x over a 7.5 s take that is 3600 PNGs (~10 GB) and as many tonemaps. Here a first
    pass only decodes and reads every frame's time (showinfo, no filter: the plate filter without
    fps= keeps the timestamps), the picks are made on those times exactly as in the <= 4x path, and
    a second pass selects just those frames by number before the plate filter. Both passes cut the
    same span with the same options, so `n` of select counts the same frames showinfo listed."""
    r = adlib.run(["ffmpeg", "-hide_banner", "-nostats", "-v", "info", *cut, "-vf", "showinfo",
                   "-fps_mode", "passthrough", "-f", "null", "-"])
    # (time, frame number) sorted by time; select's n is showinfo's n (decode output order)
    frames = sorted((float(m.group(2)), int(m.group(1))) for m in _SHOWINFO_PTS.finditer(r.stderr or ""))
    if not frames:
        raise RuntimeError(f"take {k.id}: no frame decoded for the ramp")
    picks = [frames[i][1] for i in nearest_frames(times, [t for t, _ in frames])]
    keep = sorted(set(picks))
    # the select list can be thousands of characters: FFmpeg 7+ reads the option from a file (-/opt)
    script = tmp_dir / "select.txt"
    script.write_text(adcolor.ready(f"select='{_select_expr(keep)}',{_without_fps(vf, fps)}"), encoding="utf-8")
    adlib.run(["ffmpeg", "-v", "error", "-y", *cut, "-/filter:v", str(script), "-fps_mode", "passthrough",
               str(tmp_dir / "f%05d.png")])
    hi = sorted(tmp_dir.glob("f*.png"))
    if len(hi) != len(keep):
        raise RuntimeError(f"take {k.id}: ffmpeg wrote {len(hi)} ramp frames, {len(keep)} were selected")
    slot = {n: i for i, n in enumerate(keep)}
    return hi, [slot[n] for n in picks]


def ramp_plate(ed: adlib.Edit, k: adlib.Take, src: str, vf: str, frames: int, ramp: dict, tmp_dir: Path, dst: Path,
               post_vf: str = "") -> None:
    """Plate of a speed-ramp picture: output frame n shows the source at picture.start +
    adlib.ramp_times[n]. A ramp with a slow part picks from the processed span motion interpolated
    to RAMP_FPS (minterpolate, as in the approved opening test of 07/12); a ramp that never goes
    below 1x picks the nearest native frame (ramp_is_native). `post_vf` (takes[].redact) runs on the
    assembled sequence, where frame n is output frame n, never on the frames the picker reads."""
    span = ramp["end"] - k.video_start
    times = adlib.ramp_times(frames, ed.fps, span, ramp["from"], ramp["to"])
    native = ramp_is_native(ramp)
    adlib.log(f"take {k.id}: " + (f"velocidade constante {ramp['from']:g}x, " if ramp["from"] == ramp["to"] else
                                  f"rampa de {ramp['from']:g}x a {ramp['to']:g}x, ")
              + ("quadros nativos da fonte" if native else f"interpolada a {RAMP_FPS} qps"))
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    tmp_dir.mkdir(parents=True)
    try:
        cut = ["-ss", f"{k.video_start:.4f}", "-t", f"{span + 0.15:.4f}", "-i", src, "-an"]
        if native and max(ramp["from"], ramp["to"]) > adlib.RAMP_MAX_SPEED:
            hi, picks = _sparse_native_frames(k, vf, ed.fps, times, cut, tmp_dir)
        elif native:
            # passthrough: one PNG per decoded frame, no fps= resampling; showinfo gives each
            # frame's time after the seek, so a variable-rate phone file is picked by time, not index
            r = adlib.run(["ffmpeg", "-hide_banner", "-nostats", "-v", "info", "-y", *cut,
                           "-vf", f"{_without_fps(vf, ed.fps)},showinfo", "-fps_mode", "passthrough",
                           str(tmp_dir / "f%05d.png")])
            hi = sorted(tmp_dir.glob("f*.png"))
            pts = sorted(float(m.group(2)) for m in _SHOWINFO_PTS.finditer(r.stderr or ""))
            if hi and len(pts) != len(hi):
                raise RuntimeError(f"take {k.id}: ffmpeg wrote {len(hi)} ramp frames but reported {len(pts)} times")
            picks = nearest_frames(times, pts)
        else:
            adlib.run(["ffmpeg", "-v", "error", "-y", *cut,
                       "-vf", f"{vf},minterpolate=fps={RAMP_FPS}:mi_mode=mci:mc_mode=aobmc:vsbmc=1",
                       str(tmp_dir / "f%05d.png")])
            hi = sorted(tmp_dir.glob("f*.png"))
            picks = [min(len(hi) - 1, round(t * RAMP_FPS)) for t in times]
        if not hi:
            raise RuntimeError(f"take {k.id}: the ramp produced no frames from {src}")
        # A numbered sequence read at the output rate: output frame n IS picked frame n. The concat
        # demuxer with `duration 1/fps` repeated and skipped frames (RAMP_PLATE_VERSION). Hard
        # links: a repeated pick costs no copy.
        seq = tmp_dir / "seq"
        seq.mkdir()
        for n, i in enumerate(picks):
            _link_or_copy(hi[i], seq / f"s{n:05d}.png")
        adlib.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(ed.fps), "-start_number", "0",
                   "-i", str(seq / "s%05d.png"), "-frames:v", str(frames),
                   *(["-vf", f"format=yuv420p,{post_vf}"] if post_vf else []), "-an", "-c:v", "libx264",
                   "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p", str(dst)])
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def layer_stamps(ed: adlib.Edit, k: adlib.Take) -> list:
    """File stamps of what the layers of a take read (source, matte folder files), for the base key."""
    out = []
    for ly in k.layers or []:
        out.append(file_stamp(ed.sources[ly["source"]].path))
        if ly["matte"] and ly["matte"] != "auto":
            folder = ed.rel(ly["matte"])
            out += [file_stamp(folder / n) for n in ("fgr.mp4", "pha.mp4", "matte.json")]
    return out


def take_colour(ed: adlib.Edit, i: int, k: adlib.Take, tonemap: bool) -> adcolor.Colour:
    """The colour of the plate of take `i`."""
    document = adcolor.is_document(ed.data.get("grade"))
    lead = int(round(ed.lead * ed.fps)) if i == 0 else 0
    # the frames of the ad this plate shows, the intro lead included: what the keys of a grade count
    shown = {"clock": int(round(k.out * ed.fps)) - lead, "count": k.frames + lead} if document else {}
    colour = adcolor.plate(ed, k, tonemap, split=bool(k.layers), **shown)
    if colour.moving and k.video_ramp:
        # the ramp picks frames out of the filtered ones, so a colour that follows the ad goes over the picked sequence
        colour = adcolor.plate(ed, k, tonemap, split=True, **shown)
    return colour


def colour_key(ed: adlib.Edit):
    """The colour in the key of the base. A clipforge.grade enters with the filters that draw it in each take and layer, where a table is named by
    its content: a program that makes the same tables keeps the base, and one that makes others does not. An ad with a look of its own keeps the key of always."""
    said = adcolor.identity(ed)
    if not adcolor.is_document(ed.data.get("grade")):
        return said

    def tonemap(source: adlib.Source, asked: str) -> bool:
        return wants_tonemap(asked, lambda: bool(adcolor.marks_of(source.path).transfer))

    def drawn(i: int, k: adlib.Take) -> list | None:
        shown = [ed.sources[sid] for sid in (k.video_source, *(ly["source"] for ly in k.layers or []))]
        if not all(s.path.is_file() for s in shown):
            return None                                # its stamp is empty too, and the stage that reads it says what is missing
        colour = take_colour(ed, i, k, tonemap(shown[0], k.video_tonemap))
        return [colour.under, colour.look, [adcolor.layer(ed, s, tonemap(s, s.tonemap), f"cam{n}").under for n, s in enumerate(shown[1:])]]
    return [*said, [drawn(i, k) for i, k in enumerate(ed.takes)]]


def base_receipt(ed: adlib.Edit, work: Path, blocks: bool = False) -> StageReceipt:
    """Receipt of base.mp4 and the take plates in <work> (stage_base; build.py --plan reads it too)."""
    lead_frames = int(round(ed.lead * ed.fps))
    key = input_key("base-blocks-v1" if blocks else "base-v1", tool_stamp("ffmpeg"), ed.version, ed.fps, ed.intro_frames, lead_frames,
                    ed.end_frames, ed.total_frames, colour_key(ed),
                    [[k.id, file_stamp(Path(take_source(k))), k.start, k.frames, k.frame, k.zoom, k.tonemap]
                     + ([k.picture, file_stamp(Path(take_picture(k)))] if k.picture else [])
                     # only when present, so the base key of edits without redact is unchanged
                     + ([{"redact": k.redact, "fill": redact_fill_color(ed)}] if k.redact else [])
                     + ([{"layers": k.layers, "files": layer_stamps(ed, k)}] if k.layers else [])
                     + ([{"contact": [contact_shadow.VERSION, contacts]}] if any(contacts := take_contact_shadows(ed, k)) else [])
                     + ([{"light": light}] if any(light := [p and p.identity() for p in scene_light.take_lights(
                         ed, k, k.frames, 0)]) else [])
                     + ([{"front": front.identity()}] if (front := scene_mask.take_mask(ed, k)) else [])
                     + ([{"move": move}] if any(move := [m and m.filter() for m in scene_move.take_moves(ed, k, 0)]) else [])
                     for k in ed.takes])
    outputs = [work / "base.mp4", *[work / f"v_{k.id}.mp4" for k in ed.takes]]
    return StageReceipt(work, "base", key, outputs + ([work / BASE_BLOCKS_MANIFEST] if blocks else []))


def plate_join(ed: adlib.Edit) -> str:
    """The filters of a plate on its way into the concat of the base. The black of the opening names no matrix and the plates name BT.709, so
    FFmpeg converts every plate from one to the other there, while the delivery is marked BT.709: the picture loses some levels (measured: 1.6 on
    average). The ads made before keep that, byte by byte. With a clipforge.grade the plate enters unnamed too and its values pass untouched."""
    return "setsar=1,setparams=colorspace=unknown" if adcolor.is_document(ed.data.get("grade")) else "setsar=1"


def stage_base(ed: adlib.Edit, work: Path, cache: Path | None = None, blocks: bool = False):
    """base.mp4 = intro black + take plates + end black. Single pass (default): one concat-filter
    encode of the whole timeline. `blocks` (build.py --blocks): one cached encode per segment, joined
    by stream copy (base_from_blocks), so a changed plate re-encodes only its own segment."""
    lead_frames = int(round(ed.lead * ed.fps))
    output = work / "base.mp4"
    parts = [work / f"v_{k.id}.mp4" for k in ed.takes]
    manifest = work / BASE_BLOCKS_MANIFEST
    receipt = None
    if cache is not None:
        receipt = base_receipt(ed, work, blocks)
        # block mode also needs the segment files compose reads (cache/blocks may have been deleted)
        if receipt.matches() and (not blocks or load_base_blocks(ed, work) is not None):
            adlib.log("base: montagem de imagem reaproveitada")
            note_reused()
            return
        receipt.invalidate()
        adlib.log("base: reconstruindo montagem de imagem" + (" por blocos" if blocks else ""))
    # The manifest describes the segments of a block-built base.mp4; it must never outlive it.
    manifest.unlink(missing_ok=True)
    with media_cache.reuse_scope(work, "plates", adlib.log):
        build_plates(ed, work, cache, dict(enumerate(parts)))
    if blocks:
        base_from_blocks(ed, work, cache, parts, output)
        if receipt:
            receipt.save()
        return
    inputs, filt = [], []
    n_intro = ed.intro_frames - lead_frames
    inputs += ["-f", "lavfi", "-i", f"color=c=black:s=1080x1920:r={ed.fps}:d={n_intro / ed.fps + 1}"]
    for p in parts:
        inputs += ["-i", str(p)]
    n = len(parts)
    filt.append(f"[0]format=yuv420p,setsar=1,trim=end_frame={n_intro}[s0]")
    for i in range(n):
        filt.append(f"[{i + 1}]{plate_join(ed)}[s{i + 1}]")
    if ed.end_frames:
        inputs += ["-f", "lavfi", "-i", f"color=c=black:s=1080x1920:r={ed.fps}:d={ed.end_frames / ed.fps + 1}"]
        filt.append(f"[{n + 1}]format=yuv420p,setsar=1,trim=end_frame={ed.end_frames}[s{n + 1}]")
    segs = n + 2 if ed.end_frames else n + 1      # endCard "none": the last take is the last frame
    filt.append("".join(f"[s{i}]" for i in range(segs)) + f"concat=n={segs}:v=1:a=0,fps={ed.fps}[v]")
    target = _temp_sibling(output) if receipt else output
    try:
        adlib.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(filt), "-map", "[v]",
                   "-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p", str(target)])
        frames = adlib.probe_count(adlib.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
                                              "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0",
                                              str(target)]).stdout)
        if frames != ed.total_frames:
            raise RuntimeError(f"base.mp4 has {frames} frames, expected {ed.total_frames}")
        if receipt:
            os.replace(target, output)
            receipt.save()
    finally:
        if receipt:
            target.unlink(missing_ok=True)
    adlib.log(f"base.mp4: {frames} frames")


def build_plates(ed: adlib.Edit, work: Path, cache: Path | None, outs: dict[int, Path]) -> None:
    """Encode (or take from <cache>/plate-*.mp4) the plate of every take whose index is in `outs`,
    written to outs[index]. The first take of the edit carries the intro lead. Shared by stage_base
    (every take, into <work>/v_<id>.mp4) and the range preview (only the takes the range touches,
    into its own folder), so a preview shows exactly the plates a full build would use."""
    for i, k, src, key_args, encode in plate_jobs(ed, work, set(outs)):
        out = outs[i]
        if cache is None:
            out.unlink(missing_ok=True)      # may still be a hard link to a cache entry
            encode(out)
            media_cache.note(k.id, "plate", "processed", "sem cache")
            continue
        cid, cached, legacy = plate_paths(src, key_args, cache)
        if media_cache.has_file(cached):
            adlib.log(f"take {k.id}: plate from cache")
            media_cache.note(k.id, "plate", "shared")
            note_reused()                    # it may be the heavy one (4K HDR), whatever is left to encode
        elif file_stamp(legacy) is not None:
            media_cache.adopt(legacy, cached)
            adlib.log(f"take {k.id}: plate from cache (pasta, promovida ao compartilhado)")
            media_cache.note(k.id, "plate", "legacy")
            note_reused()
        else:
            reason = plate_miss_reason(cid)
            # out can still be a hard link to a previous grade. Never let FFmpeg truncate it.
            tmp = media_cache.temp_for(cached)
            try:
                encode(tmp)
                media_cache.publish(tmp, cached)
            finally:
                tmp.unlink(missing_ok=True)
            media_cache.note(k.id, "plate", "processed", reason)
        _link_or_copy(cached, out)


def plate_paths(src: str, key_args: list, cache: Path) -> tuple[str, Path, Path]:
    """(source content id, shared entry, legacy per-folder entry) of a plate. Shared key: the source
    CONTENT instead of its path, and the path itself masked in the arguments, so a copied or renamed
    raw hits; every other argument stays in the key."""
    cid = media_cache.source_id(src)
    cached = media_cache.entry("plates", cid, input_key("plate-v2", SHARED_KEY, tool_stamp("ffmpeg"), cid,
                                                        ["<source>" if a == src else a for a in key_args]), ".mp4")
    legacy = cache / f"plate-{input_key('plate-v2', tool_stamp('ffmpeg'), file_stamp(Path(src)), key_args)}.mp4"
    return cid, cached, legacy


def plate_miss_reason(cid: str) -> str:
    return "corte, enquadramento ou cor novos" if media_cache.has_entries("plates", cid) else "fonte nova"


def plate_jobs(ed: adlib.Edit, work: Path, indexes: set[int]):
    """(index, take, picture file, cache key arguments, encode(dst)) of the plates of the takes in
    `indexes`: build_plates encodes or reuses them, build.py --plan only looks their keys up."""
    adcolor.check(ed)
    probes = check_v2_sources(ed) if ed.version >= 2 else {}
    lead_frames = int(round(ed.lead * ed.fps))
    hdr_cache: dict[str, bool] = {}

    def hdr_of(k: adlib.Take) -> bool:
        if k.video_source in probes:
            return probes[k.video_source]["hdr"]
        if k.video_source not in hdr_cache:
            hdr_cache[k.video_source] = adlib.is_hdr(take_picture(k))
        return hdr_cache[k.video_source]

    for i, k in enumerate(ed.takes):
        if i not in indexes:
            continue
        src = take_picture(k)
        lf = lead_frames if i == 0 else 0
        ramp = k.video_ramp
        tonemap = wants_tonemap(k.video_tonemap, lambda: hdr_of(k))
        colour = take_colour(ed, i, k, tonemap)
        post_look = ""
        if colour.moving and ramp:
            post_look = ",".join(_finish_filters(ed, k, colour))
            vf = ",".join(_reframe_filters(ed, k, colour) + ["setsar=1"])
        else:
            vf = take_video_filter(ed, k, tonemap, colour=colour)
        if k.video_freeze or k.video_ramp:
            # freeze: hold the frame at picture.start (the intro lead shows it too, no earlier frame;
            # the loop repeats the one processed frame until -frames:v). Ramp: the lead is the
            # start of the slow part, so the ramp spans the take plus the lead.
            lf_seek = 0.0
            if k.video_freeze and not colour.moving:
                vf += "," + FREEZE_LOOP
        else:
            lf_seek = lf / ed.fps
        # takes[].redact acts on the finished 1080x1920 frame (after the freeze loop too); a ramp
        # applies it to its assembled sequence instead (ramp_plate post_vf). Empty without redact,
        # so the plate arguments and cache keys of edits without it are unchanged.
        redact_vf = redact_filter(k, lf, ed.fps, redact_fill_color(ed)) if k.redact else ""
        # -ss before -i seeks in the take's own file timeline (format start_time added by FFmpeg);
        # -frames:v counts OUTPUT frames, so after the fps filter the take has exactly k.frames
        # (+ the intro lead) frames whatever the source frame rate.
        args = ["-ss", f"{k.video_start - lf_seek:.4f}", "-i", src, "-frames:v", str(k.frames + lf),
                "-vf", f"{vf},{redact_vf}" if redact_vf and not ramp else vf,
                "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p"]
        plans = layer_plans(ed, k, k.frames + lf, lf) if k.layers else []
        front = scene_mask.take_mask(ed, k) if plans else None
        if plans:
            # takes[].layers: one filter_complex with the take's image and the layer inputs (the
            # ramp is refused at load). Without layers the arguments are the ones above, unchanged.
            graph = layered_graph(ed, k, tonemap, plans, redact_vf, front, colour)
            args = ["-ss", f"{k.video_start - lf_seek:.4f}", "-i", src, *[a for p in plans for a in p.inputs],
                    *(front.inputs(ed.fps) if front else []),
                    "-filter_complex", graph, "-map", "[v]", "-frames:v", str(k.frames + lf),
                    "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p"]
        # plates are cached by their exact FFmpeg arguments and source file (hooks reuse the body)
        key_args = args + ([f"{RAMP_PLATE_VERSION}:{RAMP_FPS}", ramp] if ramp else [])
        if redact_vf and ramp:
            key_args += [f"redact:{redact_vf}"]
        if post_look:
            key_args += [f"cor:{post_look}"]
        post_vf = ",".join(v for v in (post_look, redact_vf) if v)
        if plans:
            # layer files enter the key by content (an automatic matte by its request), never by path
            key_args += [LAYER_PLATE_VERSION, [p.identity(k) for p in plans]]
            if any(p.contact for p in plans):        # only when on: the keys of every other plate are unchanged
                key_args += [[p.contact_identity() for p in plans if p.contact]]
            if any(p.light for p in plans):
                key_args += [[p.light.identity() for p in plans if p.light]]
            if front:
                key_args += [front.identity()]

        def encode(dst: Path, k=k, src=src, vf=vf, args=args, ramp=ramp, lf=lf, post_vf=post_vf, plans=plans,
                   front=front):
            if ramp:
                ramp_plate(ed, k, src, vf, k.frames + lf, ramp, work / f"ramp_{k.id}", dst, post_vf=post_vf)
            elif plans:
                files = {scene_mask.TOKEN: str(front.file())} if front else {}
                for p in plans:
                    files.update(p.resolve(work))
                adlib.run(["ffmpeg", "-v", "error", "-y", *[files.get(a, a) for a in args], str(dst)])
            else:
                adlib.run(["ffmpeg", "-v", "error", "-y", *args, str(dst)])

        yield i, k, src, key_args, encode


# ------------------------------------------------------------------ audio

def take_voice_gain(k: adlib.Take, wav: Path, measure=None) -> str:
    """Gain filter of one take on the voice bus. Speech is matched to -20 LUFS (the IRISAC CTA take
    was 15 dB louder than the others). B-roll is not levelled: normalising a clap or room tone to
    speech loudness would blow it up by 30 dB or more, so "ambient" keeps the raw level and "mute"
    silences the take (same duration, so the concat stays frame-exact)."""
    if k.audio == "mute":
        return "volume=0"
    if k.audio == "ambient":
        return "volume=0.00dB"
    return f"volume={-20.0 - (measure or loudness)(wav):.2f}dB"


def voice_chain(sync: bool = False, rate: int = 48000) -> str:
    """The treatment of the voice bus. Two of its filters hold the sound back: afftdn two of its steps of rate // 80
    samples, and alimiter its look-ahead of 5 ms. Together, 1439 samples at 48 kHz: the voice came 30 ms after the mouth.

    `sync` (`mix.voiceSync`) gives the time back where it is lost, at any rate, and the sound is otherwise the same: silence
    after the last sample, so nothing is cut at the end, and the first samples of afftdn dropped; alimiter has its own switch.
    It is a choice because a voice that moves changes every video already made (docs/index.html#contratos)."""
    held = 2 * (rate // 80)
    before, after, limiter = (f"apad=pad_len={held},", f"atrim=start_sample={held},asetpts=PTS-STARTPTS,", ":latency=1") if sync else ("",) * 3
    return (f"{before}highpass=f=85,afftdn=nr=12:nf=-40:tn=1,{after}equalizer=f=220:t=q:w=1.0:g=-2,equalizer=f=3200:t=q:w=1.2:g=2.5,"
            "equalizer=f=9000:t=h:g=1.5,agate=threshold=0.012:ratio=2:attack=5:release=180:range=0.35,"
            f"acompressor=threshold=-20dB:ratio=3:attack=6:release=90:makeup=2,alimiter=limit=0.9:level=false{limiter}")


def audio_inputs(ed: adlib.Edit, work: Path, cache: Path | None):
    """(mix, music, track, sfx events, take wavs, receipt or None) of the audio stage. The take words
    must already be loaded (anchors); build.py --plan loads them from its own words dry run."""
    d = ed.data
    mix = mix_settings(d)
    m = d.get("music")
    track = music_track(ed, m) if m else None
    effects = [(ev, adlib.resolve(ed, ev["at"]), adlib.resolve(ed, ev["until"]) if "until" in ev else None)
               for ev in d.get("sfx", [])]
    # The synth's seeded generator is shared by the build and its hooks. Generate effects on
    # a hit too, so later variants keep the same sequence as a full build.
    evs = [(t, x, float(ev.get("pan", 0))) for ev, at, until in effects
           for t, x in ([(at, sfxfile.samples(ed, ev, at, until))] if ev["type"] == "file" else sfxlib.expand(ev, at, until))]
    audio_takes = [work / f"a_{k.id}.wav" for k in ed.takes]
    receipt = None
    if cache is not None:
        # Compare resolved anchors, not the whole timing document, which also changes for text
        # and visual edits that leave the audio graph alone.
        music_inputs = [file_stamp(track["path"]), music_filter(ed, m, track)[0]] if track else None
        sfx_inputs = [[t, pan, hashlib.sha256(samples.tobytes()).hexdigest()] for t, samples, pan in evs]
        key = input_key("audio-v1", tool_stamp("ffmpeg"), ed.fps, ed.intro, ed.end_frames, ed.total,
                        [[k.id, k.frames, take_audio_key(k)] + ([k.audio] if k.audio != "voice" else []) for k in ed.takes],
                        mix, music_inputs, sfx_inputs)
        mix_outputs = [work / f for f in ("voice.wav", "music.wav", "sfx.wav", "mix.wav")]
        receipt = StageReceipt(work, "audio", key, [*audio_takes, *mix_outputs])
    return mix, m, track, evs, audio_takes, receipt


def stage_audio(ed: adlib.Edit, work: Path, cache: Path | None = None):
    load_timing(ed, work)
    mix, m, track, evs, audio_takes, receipt = audio_inputs(ed, work, cache)
    if receipt is not None:
        if receipt.matches():
            if track:
                warn_music_approval(track)
            adlib.log("audio: voz, trilha, efeitos e mix reaproveitados")
            return
        receipt.invalidate()
        adlib.log("audio: reconstruindo voz, trilha, efeitos e mix")
    # voice: every speech take matched to -20 LUFS first (take_voice_gain)
    chains, ins = [], []
    synthetic = words_file_synthetic(work)
    for i, (k, out) in enumerate(zip(ed.takes, audio_takes)):
        # each take is cut from its own raw file at the same -ss as its video (stage_base), so a
        # take's voice and picture come from the same file timeline (v2: no concat offset to add)
        w = extract_take_wav(k, out, 48000, cache)
        ins += ["-i", str(w)]
        dur = k.frames / ed.fps
        if k.audio == "voice" and not has_sound(k, w, synthetic):
            adlib.log(f"! take {k.id} sem som: nível da voz não ajustado (palavras sintéticas)")
            gain = "volume=0.00dB"
        else:
            gain = take_voice_gain(k, w)
        chains.append(f"[{i}]{gain},afade=t=in:d=0.01,afade=t=out:st={dur - 0.02:.4f}:d=0.02[t{i}]")
    n = len(ed.takes)
    chains.append(f"anullsrc=r=48000:cl=mono,atrim=0:{ed.intro:.4f}[si]" +
                  (f";anullsrc=r=48000:cl=mono,atrim=0:{ed.end_frames / ed.fps:.4f}[se]" if ed.end_frames else ""))
    chain = voice_chain(mix.get("voiceSync") is True)
    tail, segs = ("[se]", n + 2) if ed.end_frames else ("", n + 1)
    chains.append("[si]" + "".join(f"[t{i}]" for i in range(n)) + f"{tail}concat=n={segs}:v=0:a=1,{chain},atrim=0:{ed.total:.4f}[v]")
    adlib.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(chains), "-map", "[v]", "-ar", "48000", "-c:a", "pcm_s16le", str(work / "voice.wav")])

    # music is optional: without a licensed track (e.g. the user adds music later in the publishing
    # app) render a silent music.wav so the mix keeps the same three-input graph and loudness target.
    if not m:
        adlib.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                   "-t", f"{ed.total:.4f}", "-c:a", "pcm_s16le", str(work / "music.wav")])
        adlib.log("music: none in edit.json, silent music.wav (voice + sfx only)")
    else:
        stage_music(ed, m, work, track=track)

    # sfx
    sfxlib.render(evs, ed.total, str(work / "sfx.wav"))

    mix_tracks(work / "voice.wav", work / "music.wav", work / "sfx.wav", mix, work / "mix.wav")
    lufs = float(mix["lufs"])
    adlib.log(f"mix.wav: {loudness(work / 'mix.wav'):.1f} LUFS (target {lufs})")
    if receipt:
        receipt.save()


def voice_music_filter(mix: dict, inputs: tuple[str, str] = ("[0]", "[1]")) -> str:
    """The voice and ducked-music buses of mix_filter, labelled [v1] (voice, stereo) and [duck]
    (music after the sidechain). They lose their last blocks when an input ends: bus_filter is the
    one to render."""
    return (f"{inputs[0]}pan=stereo|c0=c0|c1=c0,asplit=2[v1][vsc];{inputs[1]}volume={mix['musicDb']}dB[mus];"
            f"[mus][vsc]sidechaincompress=threshold={mix['duckThreshold']}:ratio={mix['duckRatio']}:attack=25:release=400:knee=6[duck]")


def bus_filter(mix: dict, samples: int) -> str:
    """The two buses with exactly `samples` samples each, always the same ones: [voiceBus] and
    [musicBus]. The mix adds them up and review.py renders them apart to measure how far the music
    sits under the voice; loudnorm's second pass is linear, so that gap is the one of the delivery.

    When an input of sidechaincompress ends, the filter drops the blocks of the other input it still
    holds, and how many they are depends on the order FFmpeg reads the inputs: the last 0.09 to
    0.26 s of the mix came out silent in two builds of three (23/12/2026, 120 runs of the same
    files). So the voice and the music go into it with endless silence after them, and each bus is
    cut after it. The rate is pinned where the samples are counted: loudnorm, next in the graph of
    the mix, asks for 192 kHz, and FFmpeg may move that conversion up to the buses, where the same
    count is a quarter of the time."""
    cut = f"aformat=sample_rates=48000,atrim=end_sample={samples}"
    return ("[0]apad[voice];[1]apad[music];" + voice_music_filter(mix, ("[voice]", "[music]")) +
            f";[v1]{cut}[voiceBus];[duck]{cut}[musicBus]")


def mix_filter(mix: dict, samples: int | None = None) -> str:
    """Mix graph: voice (mono -> stereo) + music ducked by the voice + sfx. Inputs: 0 = voice,
    1 = music, 2 = sfx. `mix` values are formatted as given (see mix_settings).

    `samples`: exactly that many samples come out, always the same ones (bus_filter says why)."""
    if samples is None:
        return (voice_music_filter(mix) +
                f";[2]volume={mix['sfxDb']}dB[fx];[v1][duck][fx]amix=inputs=3:normalize=0")
    return (bus_filter(mix, samples) + f";[2]{fixed_length(samples)},volume={mix['sfxDb']}dB[fx];"
            "[voiceBus][musicBus][fx]amix=inputs=3:normalize=0")


def fixed_length(samples: int) -> str:
    """Audio filter: silence up to `samples`, nothing after it."""
    return f"apad=whole_len={samples},atrim=end_sample={samples}"


def wav_samples(path: Path) -> int:
    """Samples per channel of a PCM WAV (its stream duration in 1/sample_rate units)."""
    s = next(x for x in adlib.ffprobe_json(str(path))["streams"] if x.get("codec_type") == "audio")
    return round(float(Fraction(int(s["duration_ts"])) * Fraction(s["time_base"]) * int(s["sample_rate"])))


def _measure(cmd: list[str]) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"loudnorm measurement failed ({r.returncode}):\n{r.stderr[-2000:]}")
    return r


def mix_tracks(voice: Path, music: Path, sfx: Path, mix: dict, out: Path, *, run=None, on_measured=None) -> Path:
    """voice + music + sfx -> `out` (48 kHz s16 stereo WAV) with mix_filter and a two-pass
    loudnorm (pass 1 measures, pass 2 applies linearly) to mix["lufs"] / mix["truePeak"].

    The single implementation for build.stage_audio and music.py apply: a remix with a new track
    must sound like a fresh build with the same parameters, so the graph lives only here. The mix
    has exactly the length of `voice` (cut at the video's total by stage_audio), and the same
    inputs always give the same samples (tests/test_determinism.py).
    `mix` is completed with MIX_DEFAULTS. `run(cmd)` executes both FFmpeg passes and must return
    an object with text `.stderr` and raise on failure (music.py passes its cancellable runner);
    by default pass 1 uses subprocess.run and pass 2 adlib.run. `on_measured()` is called between
    the passes (progress reporting)."""
    mix = mix_settings({"mix": mix})
    lufs, tp = float(mix["lufs"]), float(mix["truePeak"])
    samples = wav_samples(voice)
    fc = mix_filter(mix, samples)
    ins = ["-i", str(voice), "-i", str(music), "-i", str(sfx)]
    r = (run or _measure)(["ffmpeg", "-hide_banner", *ins, "-filter_complex", f"{fc},loudnorm=I={lufs}:TP={tp}:LRA=11:print_format=json", "-f", "null", "-"])
    j = json.loads(r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1])
    if on_measured:
        on_measured()
    level = (f"loudnorm=I={lufs}:TP={tp}:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}"
             f":measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true,")
    if not math.isfinite(float(j["input_i"])):
        # nothing sounds (every take mute, no music, no effect): there is no loudness to bring to the
        # target, and loudnorm refuses measured_I=-inf
        adlib.log("! mixagem sem som nenhum: volume final não ajustado")
        level = ""
    (run or adlib.run)(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex",
                        f"{fc},{level}aresample=48000,{fixed_length(samples)}",
                        "-c:a", "pcm_s16le", str(out)])
    return out


FIT_TOLERANCE = 0.05     # s: a generated track this close to the video length was made for it (musicgen --edit)


def music_track(ed: adlib.Edit, m: dict) -> dict:
    """The track of `music` with its metadata: {path, id, generated, bpm, dropAt, outroAt, duration}.

    `music.file` is a path relative to edit.json, or a catalog id of Clips/_trilhas/catalogo.json
    (no folder, no audio extension). bpm, dropAt and outroAt written in the edit win; missing ones
    come from the catalog entry, then from the licence note (musicgen writes the exact values).
    `generated` is true when the catalog entry or the note says origin "generated" (musicgen)."""
    import music as musiclib          # music.py imports build only inside apply: no import cycle
    spec = str(m["file"])
    entry = None
    if Path(spec).suffix.lower() not in musiclib.AUDIO_EXT and "/" not in spec and "\\" not in spec:
        cpath = musiclib.DEFAULT_DIR / musiclib.CATALOG_NAME
        if not cpath.exists():
            raise ValueError(f"music.file {spec!r} is a catalog id but {cpath} does not exist (run music.py scan)")
        entry = next((t for t in musiclib.load_catalog(cpath)["tracks"] if t["id"] == spec), None)
        if entry is None:
            raise ValueError(f"music.file {spec!r} is not a track of {cpath}")
        path = musiclib.DEFAULT_DIR / entry["file"]
    else:
        path = ed.rel(spec)
        cpath = path.parent / musiclib.CATALOG_NAME
        if cpath.exists():
            entry = next((t for t in musiclib.load_catalog(cpath)["tracks"] if t["id"] == path.stem), None)
    if not path.is_file():
        raise FileNotFoundError(f"music.file: {path} not found")
    from_catalog = entry is not None and "/" not in spec and "\\" not in spec and Path(spec).suffix.lower() not in musiclib.AUDIO_EXT
    note = musiclib.find_note(path)
    meta = musiclib.parse_note(note.read_text(encoding="utf-8", errors="replace")) if note else {}
    entry = entry or {}
    info = {"path": path, "id": entry.get("id", path.stem),
            "generated": "generated" in (entry.get("origin"), meta.get("origin")),
            # same rule as music.py apply: the catalog wins, then the note's "Aprovação:" line
            "approved": entry.get("approved") if entry.get("approved") is not None else meta.get("approved"),
            "duration": float(adlib.ffprobe_json(str(path))["format"]["duration"])}
    for k in ("bpm", "dropAt", "outroAt"):
        v = m.get(k)
        if v is None and k == "bpm" and not from_catalog:
            info[k] = None             # a file path keeps the historical rule: bar snapping only with music.bpm
            continue
        info[k] = float(v) if v is not None else (entry.get(k) if entry.get(k) is not None else meta.get(k))
    if info["dropAt"] is None:
        raise ValueError(f"music: no dropAt for {path.name} (write music.dropAt or run music.py scan)")
    return info


DROP_ROUNDING_S = 0.002  # dropAt is stored with 3 decimals


def music_filter(ed: adlib.Edit, m: dict, tr: dict) -> tuple[str, str]:
    """(filter_complex for input 0 = the track, log line). The track starts so its drop (dropAt)
    lands on music.dropOn. Endings:
      ending {start, at, ...}  splice the track's real ending at `at` (bar-aligned when bpm is known),
                               the approved behaviour of licensed tracks;
      ending "outro"           generated tracks: the track from outroAt is placed at
                               total - (duration - outroAt), so the final hit lands on the last frame;
                               no bar snapping and no fade (20 ms declick at the joint only);
      no ending                1 s fade-out at the end, except for a generated track whose length
                               already matches the video (musicgen --edit): it ends on its cadence.
    """
    drop_on = adlib.resolve(ed, m["dropOn"])
    start = float(tr["dropAt"]) - drop_on
    # catalogs and licence notes keep dropAt to 3 decimals, so a track generated for this very
    # anchor (musicgen --edit) can sit a fraction of a millisecond before it: that is rounding
    if start < -DROP_ROUNDING_S:
        raise ValueError("music.dropAt is earlier than the anchor: pick a later drop or an earlier anchor")
    start = max(0.0, start)
    end_cfg = m.get("ending")
    head = f"[0]atrim={start:.3f}:{start + ed.total + 1:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.06"
    if end_cfg == "outro":
        if tr.get("outroAt") is None:
            raise ValueError("music.ending \"outro\" needs outroAt (music.outroAt, the catalog or the musicgen note)")
        tail = tr["duration"] - float(tr["outroAt"])
        xf = ed.total - tail
        if xf <= drop_on:
            raise ValueError(f"music.ending outro: the outro ({tail:.2f} s) would start at {xf:.2f} s, before the drop; "
                             "use a longer video or a track with a shorter outro")
        ms = int(round(xf * 1000))
        filt = [head + f",atrim=0:{xf:.4f},afade=t=out:st={xf - 0.02:.4f}:d=0.02[m1]",
                f"[0]atrim={float(tr['outroAt']):.4f},asetpts=PTS-STARTPTS,afade=t=in:d=0.02,adelay={ms}|{ms}[m2]",
                f"[m1][m2]amix=inputs=2:normalize=0,apad,atrim=0:{ed.total:.4f},aresample=48000[m]"]
        return ";".join(filt), f"music: start {start:.2f}s, outro from track {float(tr['outroAt']):.2f}s placed at {xf:.2f}s"
    if isinstance(end_cfg, dict):
        xf = adlib.resolve(ed, end_cfg["at"])
        es = float(end_cfg["start"])
        if tr.get("bpm"):
            bar = 4 * 60 / float(tr["bpm"]); pos = start + xf
            es = pos + round((es - pos) / bar) * bar
        filt = [head + f",afade=t=out:st={xf:.3f}:d=0.55[m1]",
                f"[0]atrim={es:.3f}:{es + ed.total:.3f},asetpts=PTS-STARTPTS,volume={end_cfg.get('gainDb', 0)}dB,afade=t=in:d=0.4,"
                f"afade=t=out:st={end_cfg.get('fadeOutAfter', 3.4)}:d={end_cfg.get('fadeDur', 0.6)},adelay={int(xf * 1000)}|{int(xf * 1000)}[m2]",
                f"[m1][m2]amix=inputs=2:normalize=0,atrim=0:{ed.total:.4f},aresample=48000[m]"]
        return ";".join(filt), f"music: start {start:.2f}s, ending splice at {xf:.2f}s from track {es:.2f}s"
    fitted = tr.get("generated") and abs((tr["duration"] - start) - ed.total) <= FIT_TOLERANCE
    if fitted:
        return (head + f",apad,atrim=0:{ed.total:.4f},aresample=48000[m]",
                f"music: start {start:.2f}s, generated track fitted to the video: no fade, ends on its cadence")
    return head + f",afade=t=out:st={ed.total - 1.0:.3f}:d=1.0,atrim=0:{ed.total:.4f},aresample=48000[m]", f"music: start {start:.2f}s, 1 s fade-out"


def stage_music(ed: adlib.Edit, m: dict, work: Path, track: dict | None = None):
    # music: start so the track's drop lands on an anchor word; end on a real musical ending (a
    # spliced ending, a generated track's outro or its own cadence) instead of a fade when possible.
    tr = track if track is not None else music_track(ed, m)
    fc, msg = music_filter(ed, m, tr)
    adlib.log(msg)
    warn_music_approval(tr)
    adlib.run(["ffmpeg", "-v", "error", "-y", "-i", str(tr["path"]), "-filter_complex", fc, "-map", "[m]", "-c:a", "pcm_s16le", str(work / "music.wav")])


def warn_music_approval(tr: dict):
    # A generated track must be heard and approved by the user before it goes into a delivery
    # (SKILL.md step 5). The build does not refuse it (a listening render is legitimate), but it
    # must say so, like music.py apply does: the Shiva Labs 0212-v2 delivery went out silently.
    if tr["generated"] and tr.get("approved") is not True:
        adlib.log(f"! {tr['id']}: faixa gerada por código ainda sem aprovação na nota; ouça e aprove antes de entregar")


# ------------------------------------------------------------------ frames / compose

def frames_receipt(ed: adlib.Edit, work: Path, overlay: Path | None = None) -> StageReceipt:
    """Receipt of the full UI render in <work>/ov: valid while the overlay folder, the renderer,
    node and the browser are the ones that produced it. The range preview reads it to reuse frames.
    `overlay`: the overlay folder to key (build.py --plan passes the one its dry run assembled)."""
    renderer = adlib.MODULE_DIR / "renderer"
    frames = [work / "ov" / f"o_{i:04d}.png" for i in range(ed.total_frames)]
    dependencies = work / ".build-cache" / "frame-dependencies.json"
    # Same candidates as frames.js's browserPath(). When that executable changes, its
    # screenshots and font rendering must be regenerated even if the overlay bytes stayed put.
    browsers = [os.environ.get("CHROME_PATH"), "C:/Program Files/Google/Chrome/Application/chrome.exe",
                "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
                "C:/Program Files/Microsoft/Edge/Application/msedge.exe"]
    key = input_key("frames-v1", ed.fps, ed.total_frames, tree_content(overlay or work / "overlay"),
                    [content_hash(renderer / name) for name in ("frames.js", "probe.js", "package-lock.json")],
                    tool_stamp("node"), [file_stamp(Path(path)) if path else None for path in browsers],
                    *adlib.browser_args(ed))
    return StageReceipt(work, "frames", key, [work / "rects.json", work / "frames-sigs.json", dependencies, *frames])


def stage_frames(ed: adlib.Edit, work: Path, workers: int, reuse: Path | None = None):
    """UI frames + rects.json (element boxes per frame: safe zones and rhythm in review.py) +
    frames-sigs.json (what each frame paints). `reuse`: a work folder whose frames with an identical
    signature are copied instead of rendered: the main version's for a hook, or `work` itself with
    --blocks (the previous ov/ stays in place until the new render is complete)."""
    renderer = adlib.MODULE_DIR / "renderer"
    ov = work / "ov"
    dependencies = work / ".build-cache" / "frame-dependencies.json"
    receipt = frames_receipt(ed, work)
    if len(list(ov.glob("o_*.png"))) == ed.total_frames and receipt.matches():
        adlib.log(f"frames: {ed.total_frames} quadros de interface reaproveitados")
        note_reused()
        return
    if not adlib.renderer_ready(renderer):
        raise RuntimeError(adlib.renderer_missing(renderer))
    receipt.invalidate()
    adlib.log(f"frames: renderizando {ed.total_frames} quadros de interface")
    dependencies.parent.mkdir(parents=True, exist_ok=True)
    dependencies.unlink(missing_ok=True)
    # Render into temp names and publish only a complete render: an interrupted or failed render
    # used to leave a half-filled ov/ that compose or the range preview could pick up. Leftovers of
    # a killed run are ours to remove (the workspace lock is held).
    for stale in [*work.glob(".ov-*.partial"), *work.glob(".ov-*.old")]:
        shutil.rmtree(stale, ignore_errors=True)
    token = f"{os.getpid()}-{time.monotonic_ns()}"
    tmp_ov = work / f".ov-{token}.partial"           # frames.js creates it
    tmp_files = {work / "rects.json": work / f".rects-{token}.partial.json",
                 work / "frames-sigs.json": work / f".frames-sigs-{token}.partial.json",
                 dependencies: dependencies.with_name(f".{dependencies.stem}-{token}.partial.json")}
    cmd = ["node", str(renderer / "frames.js"), str(work / "overlay" / "overlay.html"), str(tmp_ov), "--fps", str(ed.fps),
           "--frames", str(ed.total_frames), "--workers", str(workers),
           "--rects", str(tmp_files[work / "rects.json"]), "--sigs", str(tmp_files[work / "frames-sigs.json"]),
           "--cache-dependencies", str(tmp_files[dependencies]), *adlib.browser_args(ed)]
    if reuse and (reuse / "frames-sigs.json").exists() and (reuse / "ov").is_dir():
        cmd += ["--reuse-from", str(reuse / "ov"), "--reuse-sigs", str(reuse / "frames-sigs.json")]
    try:
        subprocess.run(cmd, check=True)
        n = len(list(tmp_ov.glob("o_*.png")))
        if n != ed.total_frames:
            raise RuntimeError(f"rendered {n} frames, expected {ed.total_frames}")
        empty = [p.name for p in tmp_ov.glob("o_*.png") if p.stat().st_size == 0]
        if empty:
            raise RuntimeError(f"frames.js wrote {len(empty)} empty frame(s) ({empty[0]}...)")
        missing = [p.name for p in tmp_files.values() if not p.is_file()]
        if missing:
            raise RuntimeError(f"frames.js did not write {', '.join(missing)}")
        _swap_folder(tmp_ov, ov)
        for final, tmp in tmp_files.items():
            os.replace(tmp, final)
    finally:
        shutil.rmtree(tmp_ov, ignore_errors=True)
        for tmp in tmp_files.values():
            tmp.unlink(missing_ok=True)
    if json.loads(dependencies.read_text(encoding="utf-8"))["allAssetsTracked"] is True:
        receipt.save()
    else:
        adlib.log("frames: reuso desativado para ativos fora da pasta overlay")


def _swap_folder(new: Path, dest: Path) -> None:
    """Replace folder `dest` with `new` (same parent). Windows cannot atomically replace a non-empty
    folder, so the old one is first renamed aside; if the second rename fails it is put back. A
    reader holding a file open in `dest` makes the first rename fail, and `dest` stays intact."""
    old = None
    if dest.exists():
        old = dest.with_name(f".{dest.name}-{os.getpid()}-{time.monotonic_ns()}.old")
        try:
            os.replace(dest, old)
        except OSError as e:
            raise RuntimeError(f"{dest} está em uso (feche o programa que lê esses quadros) e não foi trocado: {e}") from e
    try:
        os.replace(new, dest)
    except OSError:
        if old is not None:
            os.replace(old, dest)
        raise
    if old is not None:
        shutil.rmtree(old, ignore_errors=True)


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def png_format(path: Path) -> tuple[int, int]:
    """(bit depth, colour type) from the IHDR chunk, which the PNG spec requires to come first:
    bytes 24 and 25 of the file. Colour type 2 = RGB, 6 = RGBA."""
    with open(path, "rb") as f:
        head = f.read(26)
    if len(head) < 26 or head[:8] != PNG_SIGNATURE or head[12:16] != b"IHDR":
        raise ValueError(f"{path} is not a PNG with a leading IHDR chunk")
    return head[24], head[25]


def _frame_to_rgba(src: Path, dst: Path) -> None:
    if png_format(src) == (8, 6):
        try:
            os.link(src, dst)          # unchanged frame: a hard link avoids copying ~700 PNGs
        except OSError:
            shutil.copy2(src, dst)
    else:
        adlib.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-pix_fmt", "rgba", str(dst)])


def normalize_overlay_frames(ov: Path, dest: Path, workers: int = 8) -> Path:
    """Return a folder whose o_NNNN.png frames are all 8-bit RGBA.

    Chrome writes fully opaque screenshots (intro, end card) as rgb24 PNGs and the rest as rgba. The
    image2 demuxer then changes pixel format mid-sequence, FFmpeg re-initialises the filtergraph and
    the overlay restarts: one black frame where the format flips (Shiva Labs, frame 630, start of the
    end card) and the UI layer one frame late from the intro on. A single pixel format avoids the
    reinit. The renderer's folder `ov` is never modified: a mixed sequence is rebuilt in `dest`
    (rgba frames hard-linked, the others converted losslessly); a uniform rgba sequence is used as is.
    """
    frames = sorted(ov.glob("o_*.png"))
    if not frames:
        raise FileNotFoundError(f"no o_*.png frames in {ov}")
    if all(png_format(f) == (8, 6) for f in frames):
        return ov
    if dest.exists():
        shutil.rmtree(dest)        # dest is a derived folder owned by this function, never `ov`
    dest.mkdir(parents=True)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(lambda f: _frame_to_rgba(f, dest / f.name), frames))
    adlib.log(f"overlay frames normalized to rgba in {dest}")
    return dest


def count_frames(path: Path) -> int:
    r = adlib.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets",
                   "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(path)])
    return adlib.probe_count(r.stdout)


def _temp_sibling(path: Path) -> Path:
    """Unique temp path in the same folder (same volume, so os.replace is atomic), keeping the
    extension FFmpeg uses to pick the muxer. The file is created empty; ffmpeg -y overwrites it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.stem}.", suffix=f".partial{path.suffix}", dir=str(path.parent))
    os.close(fd)
    return Path(tmp)


def compose_graph(glitch: str, color: str | None, head: str = "") -> str:
    """The one graph that puts the UI layer ([1]) over the plate ([0]), for the single pass, the range preview and the
    blocks. `head`: filters of the plate before the glitch; `glitch`: when it is on. `color` (overlay.color) None keeps the
    text, and so the bytes and the cache keys, of every video made before the field. With "bt709" the plate, whose matrix is
    untagged, is declared BT.709 on the way into RGB and everything comes back with the same matrix: the plate keeps its
    values and the UI plays in the colours it was written with."""
    tag, back = "", ""
    if color == "bt709":
        tag = "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709,"
        back = "scale=out_color_matrix=bt709:out_range=tv,"
    return (f"[0]{head}{tag}rgbashift=rh=-14:bh=14:rv=4:enable='{glitch}',noise=alls=18:allf=t:enable='{glitch}'[b];"
            f"[b][1]overlay=format=auto:eof_action=pass,{back}format=yuv420p[v]")


def encode_video(base: Path, ov_dir: Path, fps: int, glitch: list, out: Path, start_number: int = 0,
                 color: str | None = None) -> Path:
    """base plate + glitch windows + UI layer -> H.264 video WITHOUT audio, BT.709 tagged.
    `ov_dir` must hold a single-format sequence (see normalize_overlay_frames). `start_number` is
    the first o_NNNN.png (the range preview keeps the absolute frame numbers of the full video;
    `glitch` is then in seconds from that frame)."""
    gl = "+".join(f"between(t,{a},{b})" for a, b in glitch) or "0"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.stem + "_untagged.mp4")
    adlib.run(["ffmpeg", "-v", "error", "-y", "-i", str(base), "-framerate", str(fps), "-start_number", str(start_number),
               "-i", str(ov_dir / "o_%04d.png"), "-filter_complex",
               compose_graph(gl, color),
               "-map", "[v]", "-r", str(fps), *X264_FINAL, "-an", str(tmp)])
    adlib.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-c", "copy", "-bsf:v", BT709_BSF, "-movflags", "+faststart", str(out)])
    tmp.unlink()
    return out


def mux_delivery(video: Path, mix: Path, out: Path) -> Path:
    """Delivered MP4 = the stems video copied as is + the mix as AAC 256k/48 kHz. No frame is
    re-encoded, so a new mix (music.py) cannot shift or alter the picture. The audio is padded or
    cut to the exact length of the picture: a mix a few samples short of it (ed.total rounded to 4
    decimals, e.g. 1153 frames = 38.43333 s -> 38.4333 s) made -shortest drop the last 2 frames, and
    an endless apad under -shortest left the last AAC packets to the muxer's timing."""
    out.parent.mkdir(parents=True, exist_ok=True)
    v = next(s for s in adlib.ffprobe_json(str(video))["streams"] if s.get("codec_type") == "video")
    samples = round(float(Fraction(int(v["duration_ts"])) * Fraction(v["time_base"]) * 48000))
    adlib.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-i", str(mix), "-map", "0:v", "-map", "1:a",
               "-c:v", "copy", "-af", f"aresample=48000,{fixed_length(samples)}", "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
               "-movflags", "+faststart", str(out)])
    return out


def write_stems_manifest(work: Path, *, fps: int, frames: int, total: float, mix: dict, output: Path,
                         video: str = "stems/video.mp4", voice: str = "voice.wav", sfx: str = "sfx.wav") -> Path:
    """Write <work>/stems/stems.json (clipforge.vertical-ad-stems v1). Paths other than `output` are
    relative to the work folder. Written to a temp file and replaced so a reader (the app) never
    sees a half-written manifest."""
    doc = {"schema": STEMS_SCHEMA, "version": 1, "video": video, "voice": voice, "sfx": sfx,
           "fps": int(fps), "frames": int(frames), "total": round(float(total), 4),
           "mix": {k: mix[k] for k in MIX_DEFAULTS}, "output": str(Path(output).resolve()),
           "createdAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    path = work / "stems" / "stems.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return path


def output_paths(ed: adlib.Edit, output: str | None = None, cover_output: str | None = None) -> tuple[Path, Path | None]:
    """Delivery and cover paths: CLI overrides (relative to the current directory) win over
    edit.json (relative to its own folder). The regression renders elsewhere this way without
    editing the approved edit.json."""
    d = ed.data
    out = Path(output).resolve() if output else ed.rel(d["output"]).resolve()
    cover = d.get("cover")
    if cover_output:
        if not cover or "at" not in cover:
            raise ValueError("--cover-output needs cover.at in edit.json")
        return out, Path(cover_output).resolve()
    return out, (ed.rel(cover["output"]).resolve() if cover else None)


def compose_receipt(ed: adlib.Edit, work: Path, timing: dict, plan: list[dict] | None) -> StageReceipt:
    """Receipt of stems/video.mp4. Block mode (`plan`): the key is the list of block keys, each one
    exactly what its frames depend on; single pass: base.mp4 and the UI PNGs by file stamp."""
    if plan is not None:
        key = input_key("compose-blocks-v1", tool_stamp("ffmpeg"), ed.fps, ed.total_frames, BT709_BSF,
                        [b["key"] for b in plan])
    else:
        key = input_key("compose-v1", tool_stamp("ffmpeg"), ed.fps, ed.total_frames, timing["glitch"],
                        X264_FINAL, BT709_BSF, file_stamp(work / "base.mp4"),
                        [file_stamp(p) for p in sorted((work / "ov").glob("o_*.png"))],
                        *filter(None, [adlib.overlay_color(ed)]))      # absent: the key of before the field
    return StageReceipt(work, "compose", key, [work / "stems" / "video.mp4"])


def stage_compose(ed: adlib.Edit, work: Path, overwrite: bool, output: str | None = None, cover_output: str | None = None,
                  *, cache: Path | None = None, blocks: bool = False):
    d = ed.data
    out, cpath = output_paths(ed, output, cover_output)
    if out.exists() and not overwrite:
        raise FileExistsError(f"{out} exists; deliveries are numbered, pick a new name or pass --overwrite")
    out.parent.mkdir(parents=True, exist_ok=True)
    t = load_timing(ed, work)
    # Item 5: the picture is encoded once into stems/video.mp4; the delivery is only a remux of it
    # with mix.wav, so music.py can swap the audio without touching frames.
    ov_dir = work / "ov"
    # Both files are built under temp names next to their destinations and validated first: stems/
    # (video.mp4 + stems.json) and the delivery are only replaced when everything succeeded, so a
    # failure leaves the previous render consistent (music.py remuxes from stems/video.mp4). The
    # temp names change nothing in the bytes: the MP4 muxer does not store the file name.
    stems_video = work / "stems" / "video.mp4"
    base = work / "base.mp4"
    plan = compose_block_plan(ed, work, t, cache) if blocks else None
    receipt = compose_receipt(ed, work, t, plan)
    reuse_video = receipt.matches()
    tmp_video = None if reuse_video else _temp_sibling(stems_video)
    tmp_out = _temp_sibling(out)
    try:
        if reuse_video:
            n = ed.total_frames  # The receipt is only written after the frame count is confirmed.
            adlib.log("compose: imagem final reaproveitada, apenas remux")
            note_reused()
        elif plan is not None:
            n = encode_blocks(ed, work, plan, tmp_video)
        else:
            adlib.log("compose: codificando imagem final")
            ov = normalize_overlay_frames(ov_dir, work / "ov_rgba")
            encode_video(base, ov, ed.fps, t["glitch"], tmp_video, color=adlib.overlay_color(ed))
            n = count_frames(tmp_video)
        if n != ed.total_frames:
            raise RuntimeError(f"stems/video.mp4 has {n} frames, expected {ed.total_frames}")
        mux_delivery(stems_video if reuse_video else tmp_video, work / "mix.wav", tmp_out)
        m = count_frames(tmp_out)
        if m != n:
            raise RuntimeError(f"{out.name}: {m} frames after muxing, the stems video has {n}")
        # Delivery first: on Windows a player holding the old MP4 makes os.replace fail, and that
        # must happen before stems/ moves on.
        os.replace(tmp_out, out)
        if tmp_video is not None:
            os.replace(tmp_video, stems_video)
            receipt.save()
    finally:
        tmp_out.unlink(missing_ok=True)
        if tmp_video is not None:
            tmp_video.unlink(missing_ok=True)
            tmp_video.with_name(tmp_video.stem + "_untagged.mp4").unlink(missing_ok=True)
    write_stems_manifest(work, fps=ed.fps, frames=ed.total_frames, total=ed.total, mix=mix_settings(d), output=out)
    if cpath:
        if not cpath.exists() or overwrite:
            cpath.parent.mkdir(parents=True, exist_ok=True)
            frame = int(round(adlib.resolve(ed, d["cover"]["at"]) * ed.fps))
            adlib.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-vf", f"select=eq(n\\,{frame})", "-frames:v", "1", str(cpath)])
        else:
            adlib.log(f"cover {cpath} exists; kept (pass --overwrite to replace it)")
    adlib.log(f"wrote {out}")


# ------------------------------------------------------------------ blocks (--blocks)
#
# Cygana 07-08/12: one plate swap re-encoded the whole base.mp4 (107-250 s) and one caption fix the
# whole stems/video.mp4 (109-199 s). In block mode both are cut at the segments of base_segments()
# (intro black, each take plate, end black), long segments further into BLOCK_SECONDS sub-blocks
# counted from the segment start (so trimming a take's end only touches its last sub-block). Each
# block is an independent encode (it starts on an IDR; x264 GOPs are closed by default), cached in
# <cache>/blocks/ under a key of exactly what its frames depend on, and the full file is the concat
# demuxer's stream copy of the blocks. A block that is reused is copied bit for bit, so the frames
# outside a change are identical to the previous export.
#
# Exactness of the keys:
#   base block    = its source (plate content hash, or "black"), frame count, filter graph, encoder.
#   compose block = its base block key + offset inside it (H.264 decoding is bit exact, and every
#                   base block decodes alone), the content hash of each UI PNG of its range, the
#                   glitch frames inside it (block-local), the filter graph and encoder. A cut that
#                   shifts animations changes the PNGs of the later frames, so those blocks miss.
#
# Block mode is opt-in because its delivered bytes differ from the single pass (other GOP layout):
# approved edits re-rendered without --blocks keep their exact bytes.
BLOCK_SECONDS = 4
# Same encoder as stage_base's single pass, so a block base has the plates' generation count.
BASE_X264 = ["-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p"]
# The concat demuxer copies streams: every block must carry the same SPS/PPS. A plate segment and a
# black segment get different colour VUI from FFmpeg (plate frames are tagged BT.709, the colour
# source is not), so the VUI is rewritten to the one of the single-pass base (range tv, BT.709
# primaries/transfer, matrix unspecified). Only metadata changes; the compose overlay was measured
# to give identical pixels for every range/primaries/transfer tag as long as the matrix stays
# unspecified, which is what the single pass produces.
BASE_VUI_BSF = "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=2:video_full_range_flag=0"


def blocks_default() -> bool:
    """--blocks default: CLIPFORGE_VERTICAL_AD_BLOCKS=1 turns block mode on for a machine."""
    return os.environ.get(BLOCKS_ENV, "").strip().lower() in {"1", "true", "yes", "on"}


def blocks_folder(work: Path, cache: Path | None, create: bool = True) -> Path:
    """<cache>/blocks (shared by the main version and its hooks), or the work folder's own cache."""
    folder = (cache if cache is not None else work / ".build-cache") / "blocks"
    if create:
        folder.mkdir(parents=True, exist_ok=True)
    return folder


def file_digest(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def stream_extradata(path: Path) -> str:
    """Hash of the H.264 SPS/PPS (avcC) of the first video stream."""
    r = adlib.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=extradata_hash",
                   "-show_data_hash", "sha256", "-of", "csv=p=0", str(path)])
    return r.stdout.strip()


def check_timeline(path: Path, frames: int) -> None:
    """The joined video must have `frames` packets whose presentation times start at 0 and step by
    exactly one frame: a joint that drops, duplicates or shifts a frame would show up here (and as
    audio drift after mux_delivery, which copies the video and pads the audio to it)."""
    r = adlib.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts",
                   "-of", "csv=p=0", str(path)])
    pts = sorted(int(x) for x in r.stdout.split() if x.strip() and x.strip() != "N/A")
    if len(pts) != frames:
        raise RuntimeError(f"{path.name}: {len(pts)} frames with timestamps, expected {frames}")
    steps = {b - a for a, b in zip(pts, pts[1:])}
    if pts and (pts[0] != 0 or len(steps) > 1):
        raise RuntimeError(f"{path.name}: timestamps not continuous at the block joints "
                           f"(first {pts[0]}, steps {sorted(steps)[:5]})")


def _block_meta(path: Path) -> Path:
    return path.with_suffix(".json")


def cached_block(path: Path, frames: int) -> dict | None:
    """The metadata of a finished block, or None. A block is published as <key>.mp4 and then its
    <key>.json; both must be there and agree, so a crash in between is a miss, never a reuse."""
    try:
        meta = json.loads(_block_meta(path).read_text(encoding="utf-8"))
        size = path.stat().st_size
    except (OSError, UnicodeError, ValueError):
        return None
    if meta.get("frames") != frames or meta.get("bytes") != size or not size or not meta.get("extradata"):
        return None
    return meta


def publish_block(path: Path, frames: int, encode) -> dict:
    """Run `encode(tmp)` into a temp sibling of `path`, validate it (frame count, non-empty, SPS/PPS
    readable) and only then move it into place and write its metadata."""
    tmp = _temp_sibling(path)
    try:
        encode(tmp)
        got = count_frames(tmp)
        if got != frames or not tmp.stat().st_size:
            raise RuntimeError(f"block {path.name}: {got} frames, expected {frames}")
        meta = {"frames": frames, "bytes": tmp.stat().st_size, "extradata": stream_extradata(tmp)}
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    write_json(_block_meta(path), meta)
    return meta


def join_blocks(files: list[Path], metas: list[dict], frames: int, out: Path, extra: list[str], fps: int) -> None:
    """Concat demuxer stream copy of `files` into `out` (a temp path the caller publishes)."""
    extradata = {m["extradata"] for m in metas}
    if len(extradata) != 1:
        # Never happens with identical encoder settings; a stream copy would decode garbage after
        # the first joint, so stop instead of delivering it.
        raise RuntimeError(f"blocks have different SPS/PPS ({len(extradata)} variants): delete {files[0].parent} and build again")
    lst = _temp_sibling(out.with_suffix(".txt"))
    try:
        # paths are absolute; the concat syntax escapes a quote as '\''. Each block declares its
        # exact length (frames / fps): the demuxer otherwise places the next block at the end of
        # the previous one's last packet, and a plate whose last frame came out a few ticks short
        # (real Pixel ramp R1 and R11: 3.233008 s for 97 frames) shifted every later frame.
        lst.write_text("".join("file '" + f.resolve().as_posix().replace("'", "'\\''") + "'\n"
                               f"duration {m['frames'] / fps:.6f}\n" for f, m in zip(files, metas)), encoding="utf-8")
        adlib.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-map", "0:v",
                   "-c", "copy", *extra, str(out)])
    finally:
        lst.unlink(missing_ok=True)
    n = count_frames(out)
    if n != frames:
        raise RuntimeError(f"{out.name}: {n} frames after joining the blocks, expected {frames}")
    check_timeline(out, frames)


def _segment_label(ed: adlib.Edit, seg) -> str:
    return ed.takes[seg].id if isinstance(seg, int) else {"intro": "abertura", "end": "tela final"}[seg]


def base_block(ed: adlib.Edit, seg, n: int, plate: Path | None) -> tuple[list[str], str, str]:
    """(FFmpeg inputs, filter, cache key) of one base block: take plate `plate` (keyed by its bytes)
    for a take segment, colour black for 'intro'/'end'."""
    fps = ed.fps
    if isinstance(seg, int):
        inputs = ["-f", "lavfi", "-i", f"color=c=black:s=1080x1920:r={fps}:d=1", "-i", str(plate)]
        filt = (f"[0]format=yuv420p,setsar=1,trim=end_frame=0[s0];[1]{plate_join(ed)}[s1];"
                f"[s0][s1]concat=n=2:v=1:a=0,fps={fps}[v]")
        source = ["plate", file_digest(plate)]
    else:
        inputs = ["-f", "lavfi", "-i", f"color=c=black:s=1080x1920:r={fps}:d={n / fps + 1}"]
        filt = f"[0]format=yuv420p,setsar=1,trim=end_frame={n},fps={fps}[v]"
        source = ["black"]
    return inputs, filt, input_key("base-block-v1", tool_stamp("ffmpeg"), fps, n, filt, BASE_X264, BASE_VUI_BSF, source)


def base_from_blocks(ed: adlib.Edit, work: Path, cache: Path | None, parts: list[Path], output: Path) -> None:
    """base.mp4 from one cached encode per base segment, joined by stream copy, plus
    <work>/base-blocks.json (segments, keys and files) for compose_block_plan.

    A plate segment is encoded with the single pass's own graph, its concat filter included (fed a
    zero-frame black input): FFmpeg's format negotiation in that filter converts the BT.709-tagged
    plates to the unspecified matrix of the colour source, and a plain re-encode of the plate would
    skip that conversion and change the colours of every take against the single-pass base (plate_join
    says when there is no conversion to keep)."""
    folder = blocks_folder(work, cache)
    started = time.perf_counter()
    segments, metas, reused, encoded = [], [], [], []
    for seg, start, n in base_segments(ed):
        if n == 0:
            continue                       # intro fully covered by the lead of the first plate
        label = _segment_label(ed, seg)
        inputs, filt, key = base_block(ed, seg, n, parts[seg] if isinstance(seg, int) else None)
        path = folder / f"base-{key}.mp4"
        meta = cached_block(path, n)
        if meta is None:
            t0 = time.perf_counter()
            meta = publish_block(path, n, lambda tmp, inputs=inputs, filt=filt, n=n: adlib.run(
                ["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", filt, "-map", "[v]", "-frames:v", str(n),
                 *BASE_X264, "-bsf:v", BASE_VUI_BSF, "-an", str(tmp)]))
            encoded.append(f"{label} ({n} quadros, {time.perf_counter() - t0:.1f} s)")
        else:
            reused.append(label)
        segments.append({"segment": label, "start": start, "frames": n, "key": key, "file": str(path)})
        metas.append(meta)
    target = _temp_sibling(output)
    t0 = time.perf_counter()
    try:
        join_blocks([Path(s["file"]) for s in segments], metas, ed.total_frames, target, [], ed.fps)
        os.replace(target, output)
    finally:
        target.unlink(missing_ok=True)
    write_json(work / BASE_BLOCKS_MANIFEST, {"base": file_stamp(output), "fps": ed.fps, "frames": ed.total_frames,
                                            "segments": segments})
    if not encoded:
        note_reused()                      # one block encoded takes what the whole picture would
    adlib.log(f"base: {len(segments)} blocos; reaproveitados: {', '.join(reused) or 'nenhum'}; "
              f"recodificados: {'; '.join(encoded) or 'nenhum'}; junção {time.perf_counter() - t0:.1f} s; "
              f"total {time.perf_counter() - started:.1f} s")
    adlib.log(f"base.mp4: {ed.total_frames} frames")


def load_base_blocks(ed: adlib.Edit, work: Path) -> list[dict] | None:
    """The segments of the current base.mp4 when it was built by blocks for this edit's timeline,
    else None (single-pass base, base rebuilt since, or segment files gone)."""
    try:
        doc = json.loads((work / BASE_BLOCKS_MANIFEST).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        return None
    if doc.get("base") != file_stamp(work / "base.mp4") or doc.get("fps") != ed.fps or doc.get("frames") != ed.total_frames:
        return None
    expected = [(start, n) for _, start, n in base_segments(ed) if n > 0]
    segments = doc.get("segments") or []
    if [(s.get("start"), s.get("frames")) for s in segments] != expected:
        return None
    if any(cached_block(Path(s["file"]), s["frames"]) is None for s in segments):
        return None
    return segments


def glitch_frames(windows: list, fps: int, total: int) -> set[int]:
    """Output frames inside the glitch windows: encode_video's between(t, a, b), both ends included."""
    out = set()
    for a, b in windows:
        lo, hi = max(0, math.ceil(a * fps - 1e-6)), min(total - 1, math.floor(b * fps + 1e-6))
        out.update(range(lo, hi + 1))
    return out


def _frame_ranges(frames: list[int]) -> list[tuple[int, int]]:
    ranges = []
    for f in sorted(frames):
        if ranges and f == ranges[-1][1] + 1:
            ranges[-1] = (ranges[-1][0], f)
        else:
            ranges.append((f, f))
    return ranges


def compose_block_filter(lo: int, hi: int, glitched: list[int], color: str | None = None) -> str:
    """encode_video's graph for frames [lo, hi) of one base block. The glitch is enabled by the
    block-local frame number `n` instead of the time: exact, and the same for a block wherever it
    lands in the timeline."""
    gl = "+".join(f"between(n,{a},{b})" for a, b in _frame_ranges(glitched)) or "0"
    return compose_graph(gl, color, f"trim=start_frame={lo}:end_frame={hi},setpts=PTS-STARTPTS,")


def compose_block_plan(ed: adlib.Edit, work: Path, timing: dict, cache: Path | None) -> list[dict] | None:
    """The compose blocks with their keys, or None (and a log line) when base.mp4 was not built by
    blocks for this timeline: compose then falls back to the single pass."""
    segments = load_base_blocks(ed, work)
    if segments is None:
        adlib.log("compose: base.mp4 não foi montada por blocos para esta edição; codificação única "
                  "(rode --stages base --blocks para compor por blocos)")
        return None
    ov = work / "ov"
    names = [ov / f"o_{i:04d}.png" for i in range(ed.total_frames)]
    missing = [p.name for p in names if not p.is_file()]
    if missing:
        raise FileNotFoundError(f"{ov}: {len(missing)} UI frame(s) missing ({missing[0]}...); run the frames stage")
    with ThreadPoolExecutor(max_workers=8) as pool:
        digests = list(pool.map(file_digest, names))
    return compose_blocks(ed, segments, digests, timing, blocks_folder(work, cache))


def compose_blocks(ed: adlib.Edit, segments: list[dict], digests: list[str] | None, timing: dict,
                   folder: Path) -> list[dict]:
    """The compose blocks of the base `segments` with their keys and files. build.py --plan passes
    segments whose base block key is still unknown (key None) or no UI digests (None): those
    blocks come back with key and file None."""
    glitched = glitch_frames(timing["glitch"], ed.fps, ed.total_frames)
    cap = max(1, BLOCK_SECONDS * ed.fps)
    plan = []
    for s in segments:
        parts = range(0, s["frames"], cap)
        for j, lo in enumerate(parts):
            hi = min(s["frames"], lo + cap)
            f0, f1 = s["start"] + lo, s["start"] + hi
            filt = compose_block_filter(lo, hi, [f - f0 for f in range(f0, f1) if f in glitched], adlib.overlay_color(ed))
            key = None
            if s["key"] is not None and digests is not None:
                key = input_key("compose-block-v1", tool_stamp("ffmpeg"), ed.fps, X264_FINAL, filt, s["key"], digests[f0:f1])
            plan.append({"label": s["segment"] + (f".{j + 1}" if len(parts) > 1 else ""), "f0": f0, "f1": f1,
                         "base": Path(s["file"]) if s.get("file") else None, "filter": filt, "key": key,
                         "file": folder / f"video-{key}.mp4" if key else None})
    return plan


def _block_overlay(ov: Path, f0: int, f1: int, dest: Path) -> None:
    """o_<f0>..o_<f1-1>.png as 8-bit RGBA in `dest` (normalize_overlay_frames, per block)."""
    dest.mkdir(parents=True)
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda i: _frame_to_rgba(ov / f"o_{i:04d}.png", dest / f"o_{i:04d}.png"), range(f0, f1)))


def encode_blocks(ed: adlib.Edit, work: Path, plan: list[dict], out: Path) -> int:
    """stems video from the compose blocks: missing blocks are encoded and cached, then all are
    joined by stream copy into `out` with the BT.709 tags and faststart. Returns the frame count."""
    started = time.perf_counter()
    metas, reused, encoded = [], [], []
    for b in plan:
        n = b["f1"] - b["f0"]
        meta = cached_block(b["file"], n)
        if meta is not None:
            reused.append(b["label"])
            metas.append(meta)
            continue
        t0 = time.perf_counter()
        frames_dir = b["file"].with_name(f".{b['file'].stem}-{os.getpid()}.frames")
        shutil.rmtree(frames_dir, ignore_errors=True)
        try:
            _block_overlay(work / "ov", b["f0"], b["f1"], frames_dir)
            meta = publish_block(b["file"], n, lambda tmp, b=b, n=n, frames_dir=frames_dir: adlib.run(
                ["ffmpeg", "-v", "error", "-y", "-i", str(b["base"]), "-framerate", str(ed.fps),
                 "-start_number", str(b["f0"]), "-i", str(frames_dir / "o_%04d.png"), "-filter_complex", b["filter"],
                 "-map", "[v]", "-frames:v", str(n), "-r", str(ed.fps), *X264_FINAL, "-an", str(tmp)]))
        finally:
            shutil.rmtree(frames_dir, ignore_errors=True)
        metas.append(meta)
        encoded.append(f"{b['label']} (quadros {b['f0']}-{b['f1'] - 1}, {time.perf_counter() - t0:.1f} s)")
        adlib.log(f"compose: bloco {b['label']} recodificado (quadros {b['f0']}-{b['f1'] - 1}) em {time.perf_counter() - t0:.1f} s")
    t0 = time.perf_counter()
    join_blocks([b["file"] for b in plan], metas, ed.total_frames, out, ["-bsf:v", BT709_BSF, "-movflags", "+faststart"], ed.fps)
    if not encoded:
        note_reused()
    adlib.log(f"compose: {len(plan)} blocos; reaproveitados {len(reused)}: {', '.join(reused) or 'nenhum'}; "
              f"recodificados {len(encoded)}: {'; '.join(encoded) or 'nenhum'}; junção {time.perf_counter() - t0:.1f} s; "
              f"total {time.perf_counter() - started:.1f} s")
    return ed.total_frames


# ------------------------------------------------------------------ range preview (--range)
#
# Pixel 07/12: each opening test (slow motion, freeze, ramp) cost a full 5-6 min render, and the
# fast tests were hand-made FFmpeg cuts without UI or captions. --range renders only an interval of
# the OUTPUT timeline with the real plates (picture freeze and ramp included), the UI layer with
# captions and the mixed audio, into <work>/preview/range-<a>-<b>.mp4. It never writes the edit's
# output, base.mp4, ov/ or stems/, and it reuses every cache: the plate cache, the full UI render
# when its receipt still matches, and the audio stage (whose mix needs the whole timeline anyway:
# loudnorm and ducking are measured over the full video, so the range plays at delivery level).

PREVIEW_DIR = "preview"


def range_bound(ed: adlib.Edit, text: str) -> float:
    """A range bound: seconds of the output (`5`, `2.5`) or any edit anchor (`R2+1.0`, `R1:recado`,
    `end`, `total`). Anchors on words need the words stage (timing.js)."""
    text = text.strip()
    if not text:
        raise ValueError("empty bound")
    try:
        value = float(text)
    except ValueError:
        return adlib.resolve(ed, text)
    if not math.isfinite(value):
        raise ValueError(f"{text} is not a time")
    return value


def parse_range(ed: adlib.Edit, spec: str) -> tuple[float, float]:
    """`A:B` or `A..B` -> (a, b) in output seconds. Anchors contain ':' too (`R1:recado`), so every
    ':' is tried as the separator and exactly one split must give two valid bounds; `..` is never
    part of an anchor and can be used when a split is ambiguous."""
    if ".." in spec:
        splits = [tuple(spec.split("..", 1))]
    else:
        splits = [(spec[:i], spec[i + 1:]) for i, c in enumerate(spec) if c == ":"]
    if not splits:
        raise ValueError(f"--range {spec!r}: write A:B (seconds or anchors, e.g. 0:5 or R1:R2+1.0)")
    found, errors = [], []
    for a, b in splits:
        try:
            found.append((range_bound(ed, a), range_bound(ed, b)))
        except (KeyError, ValueError, IndexError) as e:
            errors.append(f"{a!r} : {b!r} -> {e}")
    if not found:
        raise ValueError(f"--range {spec!r}: no reading gives two valid bounds ({'; '.join(errors)})")
    if len(set(found)) > 1:
        raise ValueError(f"--range {spec!r} is ambiguous; separate the bounds with '..' (e.g. R1:recado..R2)")
    a, b = found[0]
    if b <= a:
        raise ValueError(f"--range {spec!r}: the end ({b:.3f} s) must be after the start ({a:.3f} s)")
    return a, b


def range_frames(ed: adlib.Edit, a: float, b: float) -> tuple[int, int]:
    """[f0, f1) output frames of the range, rounded to the nearest frame and clipped to the video."""
    f0 = max(0, int(round(a * ed.fps)))
    f1 = min(ed.total_frames, int(round(b * ed.fps)))
    if f0 >= ed.total_frames:
        raise ValueError(f"--range starts at {a:.3f} s, after the end of the video ({ed.total:.3f} s)")
    if f1 <= f0:
        raise ValueError(f"--range {a:.3f}-{b:.3f} s is shorter than one frame")
    if b * ed.fps > ed.total_frames + 0.5:
        adlib.log(f"! --range: end {b:.3f} s clipped to the video end {ed.total:.3f} s")
    return f0, f1


def base_segments(ed: adlib.Edit) -> list[tuple[object, int, int]]:
    """The base plate as (segment, first frame, frame count), in the order stage_base concatenates
    them: 'intro' black (minus the lead shown by the first plate), each take index, 'end' black."""
    lead = int(round(ed.lead * ed.fps))
    segs, f = [], 0
    for seg, n in [("intro", ed.intro_frames - lead)] + [(i, k.frames + (lead if i == 0 else 0)) for i, k in enumerate(ed.takes)] \
            + ([("end", ed.end_frames)] if ed.end_frames else []):
        segs.append((seg, f, n))
        f += n
    assert f == ed.total_frames, (f, ed.total_frames)
    return segs


def range_base(ed: adlib.Edit, work: Path, cache: Path | None, f0: int, f1: int, folder: Path) -> Path:
    """Base plate of frames [f0, f1): only the plates of the takes the range touches are built (from
    the plate cache when present), trimmed and concatenated like stage_base does."""
    touched = [(seg, start, n) for seg, start, n in base_segments(ed) if n > 0 and start < f1 and start + n > f0]
    plates = {seg: folder / f"v_{ed.takes[seg].id}.mp4" for seg, _, _ in touched if isinstance(seg, int)}
    with media_cache.reuse_scope(work, "rangePlates", adlib.log):
        build_plates(ed, work, cache, plates)
    inputs, filt = [], []
    for j, (seg, start, n) in enumerate(touched):
        lo, hi = max(f0, start) - start, min(f1, start + n) - start
        if isinstance(seg, int):
            inputs += ["-i", str(plates[seg])]
            filt.append(f"[{j}]{plate_join(ed)},trim=start_frame={lo}:end_frame={hi},setpts=PTS-STARTPTS[s{j}]")
        else:
            inputs += ["-f", "lavfi", "-i", f"color=c=black:s=1080x1920:r={ed.fps}:d={(hi - lo) / ed.fps + 1}"]
            filt.append(f"[{j}]format=yuv420p,setsar=1,trim=end_frame={hi - lo}[s{j}]")
    filt.append("".join(f"[s{j}]" for j in range(len(touched))) + f"concat=n={len(touched)}:v=1:a=0,fps={ed.fps}[v]")
    out = folder / "base.mp4"
    adlib.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(filt), "-map", "[v]",
               "-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p", str(out)])
    n = count_frames(out)
    if n != f1 - f0:
        raise RuntimeError(f"range base has {n} frames, expected {f1 - f0}")
    return out


def range_ui_frames(ed: adlib.Edit, work: Path, workers: int, f0: int, f1: int, folder: Path) -> Path:
    """UI frames o_<f0>..o_<f1-1>.png (absolute numbers) in folder/ov: hard links to the full render
    when its receipt still matches the overlay, else rendered by frames.js for the range only."""
    ov = folder / "ov"
    ov.mkdir(parents=True, exist_ok=True)
    names = [f"o_{i:04d}.png" for i in range(f0, f1)]
    full = work / "ov"
    if len(list(full.glob("o_*.png"))) == ed.total_frames and frames_receipt(ed, work).matches():
        for name in names:
            _link_or_copy(full / name, ov / name)
        adlib.log(f"range: {len(names)} quadros de interface reaproveitados do render completo")
        return ov
    renderer = adlib.MODULE_DIR / "renderer"
    if not adlib.renderer_ready(renderer):
        raise RuntimeError(adlib.renderer_missing(renderer))
    adlib.log(f"range: renderizando {len(names)} quadros de interface")
    subprocess.run(["node", str(renderer / "frames.js"), str(work / "overlay" / "overlay.html"), str(ov),
                    "--fps", str(ed.fps), "--from", str(f0), "--to", str(f1 - 1),
                    "--workers", str(max(1, min(workers, len(names)))), *adlib.browser_args(ed)], check=True)
    missing = [name for name in names if not (ov / name).is_file()]
    if missing:
        raise RuntimeError(f"range: frames.js did not write {len(missing)} frames ({missing[0]}...)")
    return ov


def render_range(ed: adlib.Edit, work: Path, cache: Path | None, spec: str, workers: int) -> Path:
    """<work>/preview/range-<a>-<b>.mp4 for --range `spec` (see the section comment above)."""
    t = load_timing(ed, work)                 # words for anchors, glitch windows for the compose
    a, b = parse_range(ed, spec)
    f0, f1 = range_frames(ed, a, b)
    mix = work / "mix.wav"
    if not mix.is_file():
        raise FileNotFoundError(f"{mix} not found: run the audio stage before --range")
    name = f"range-{f0 / ed.fps:.2f}-{f1 / ed.fps:.2f}"
    preview = work / PREVIEW_DIR
    folder = preview / f".{name}.tmp"
    if folder.exists():
        shutil.rmtree(folder)                 # a previous interrupted preview of the same range
    folder.mkdir(parents=True)
    out = preview / f"{name}.mp4"
    tmp_out = _temp_sibling(out)
    try:
        adlib.log(f"range: quadros {f0}-{f1 - 1} ({f0 / ed.fps:.3f}-{f1 / ed.fps:.3f} s) de {ed.total_frames}")
        base = range_base(ed, work, cache, f0, f1, folder)
        ov = normalize_overlay_frames(range_ui_frames(ed, work, workers, f0, f1, folder), folder / "ov_rgba")
        t0 = f0 / ed.fps
        glitch = [[round(x - t0, 4), round(y - t0, 4)] for x, y in t["glitch"] if y > t0 and x < f1 / ed.fps]
        video = encode_video(base, ov, ed.fps, glitch, folder / "video.mp4", start_number=f0, color=adlib.overlay_color(ed))
        wav = folder / "mix.wav"
        adlib.run(["ffmpeg", "-v", "error", "-y", "-i", str(mix), "-af",
                   f"atrim=start={t0:.6f}:end={f1 / ed.fps:.6f},asetpts=PTS-STARTPTS", "-c:a", "pcm_s16le", str(wav)])
        mux_delivery(video, wav, tmp_out)
        n = count_frames(tmp_out)
        if n != f1 - f0:
            raise RuntimeError(f"{out.name}: {n} frames, expected {f1 - f0}")
        os.replace(tmp_out, out)              # a preview of the same range is replaced on purpose
    finally:
        tmp_out.unlink(missing_ok=True)
        shutil.rmtree(folder, ignore_errors=True)
    adlib.log(f"wrote {out}")
    return out


def main():
    ap = argparse.ArgumentParser(description="Build a vertical ad (base, audio, UI and delivery) from its edit.json.")
    ap.add_argument("edit", help="edit.json of the video (clipforge.vertical-ad-edit v1 or v2)")
    ap.add_argument("--work", required=True,
                    help="work folder of this video, e.g. artifacts/vertical-ad/<slug>; reuse it to rebuild only what changed")
    ap.add_argument("--stages", default=",".join(STAGES),
                    help="stages to run, comma-separated (default: %(default)s); words may load Whisper: "
                         "run it through whisper_lock.py")
    ap.add_argument("--workers", type=int, default=2,
                    help="browser pages that render the UI frames in parallel (default: %(default)s)")
    ap.add_argument("--overwrite", action="store_true",
                    help="replace an existing delivery; without it the build refuses (deliveries get new names)")
    ap.add_argument("--output", help="delivered MP4; overrides edit.json output")
    ap.add_argument("--cover-output", help="cover PNG; overrides edit.json cover.output")
    ap.add_argument("--hook", help="versions to build: main and/or hook ids, comma-separated (default: main + every hook)")
    ap.add_argument("--cache-dir", help="shared cache of words, take audio and plates (default: $CLIPFORGE_VA_CACHE_DIR, "
                                        "else ~/.cache/clipforge/vertical-ad); an empty folder gives a build without cache")
    ap.add_argument("--no-whisper", action="store_true",
                    help="words stage from cached words only: fails listing the takes that need Whisper, never loads it")
    ap.add_argument("--redo-words", metavar="TAKES",
                    help="take ids, comma-separated, whose cached Whisper words are transcribed again and replaced "
                         "(a wrong word or time in the cache); needs the words stage and the Whisper queue")
    ap.add_argument("--allow-synthetic-words", action="store_true",
                    help="drafts only: let compose write an MP4 whose words were spaced from the text, not transcribed "
                         "(words.json synthetic: true); a room at N7 is refused anyway")
    ap.add_argument("--range", help="preview only A:B of the output timeline (seconds or anchors, e.g. 0:5 or R1:R2+1.0) "
                                    "into <work>/preview/range-<a>-<b>.mp4; base/frames/compose render just that interval")
    ap.add_argument("--plan", action="store_true",
                    help="only say what the build would redo (stages, Whisper per take, plates, --blocks blocks, UI "
                         "frames) and why, from the same receipts and cache keys: renders and transcribes nothing, takes "
                         "no render or Whisper turn and writes only <work>/.build-cache/plan.json")
    ap.add_argument("--blocks", action=argparse.BooleanOptionalAction, default=None,
                    help="base and compose by cached blocks: a change re-encodes only the blocks it touches "
                         f"(default: off, or on with {BLOCKS_ENV}=1; the delivered bytes differ from the single pass)")
    args = ap.parse_args()
    if args.cache_dir:
        media_cache.set_root(args.cache_dir)
    if args.blocks is None:
        args.blocks = blocks_default()
    main_ed = adlib.load_edit(args.edit)
    root = Path(args.work).resolve(); root.mkdir(parents=True, exist_ok=True)
    versions = select_versions(main_ed, args.hook)
    if (args.output or args.cover_output) and len(versions) > 1:
        raise SystemExit("--output/--cover-output name one delivery: pass --hook with a single version")
    if args.range is not None:
        if len(versions) > 1:
            raise SystemExit("--range previews one version: pass --hook main or --hook <id>")
        if args.output or args.cover_output:
            raise SystemExit("--range writes <work>/preview/range-<a>-<b>.mp4; it takes no --output/--cover-output")
    stages = [s.strip() for s in args.stages.split(",") if s.strip()]
    for st in stages:
        if st not in STAGES:
            raise SystemExit(f"unknown stage {st}")
    if args.redo_words is not None:
        set_redo(main_ed, [t.strip() for t in args.redo_words.split(",") if t.strip()], stages, args.no_whisper)
    if args.plan:
        if args.range is not None:
            raise SystemExit("--plan describes the full build; it takes no --range")
        import buildplan
        buildplan.main(main_ed, root, versions, stages, args)
        return
    # The workspace lock protects incremental state for the whole build. The render slot limits
    # heavy stages across workspaces and is taken per stage (render_lock.BuildTurns), so a short
    # --range preview can run between two stages of a long build; a --range job is short.
    per_version = len(RENDER_STAGES.intersection(stages))
    if args.range is not None:
        per_version = min(per_version, 1)    # base/frames/compose become one range render
    turns = BuildTurns(root.name, SHORT if args.range is not None else LONG, render_turns=per_version * len(versions))
    try:
        with workspace_lock(root), turns:
            run_build(main_ed, root, versions, stages, args, turns)
    except WordsNotCached as e:
        raise SystemExit(f"--no-whisper: {e}. Rode a etapa words pela fila do Whisper:\n  {whisper_command(args.edit, args.work, len(e.takes))}")
    finally:
        if turns.stages:
            adlib.log(f"tempos: {turns.summary()}")


def set_redo(ed: adlib.Edit, takes: list[str], stages: list[str], no_whisper: bool) -> None:
    """--redo-words: remember which takes to transcribe again, or stop saying what is wrong with the request."""
    global _redo_takes
    voices = {k.id for v in (ed, *(adlib.load_edit(ed.path, hook=h) for h in ed.hook_ids)) for k in v.takes if k.audio == "voice"}
    unknown = [t for t in takes if t not in voices]
    if unknown or not takes:
        raise SystemExit(f"--redo-words: {', '.join(unknown) or 'nenhum trecho'} não é trecho com fala deste edit ({', '.join(sorted(voices))})")
    if "words" not in stages or no_whisper:
        raise SystemExit("--redo-words transcreve de novo: rode com a etapa words e sem --no-whisper")
    _redo_takes = frozenset(takes)
    _redone.clear()


def redo_command(ed: adlib.Edit, work: Path, takes: list[str]) -> str:
    """The queued command that transcribes these takes again over the cached words."""
    root, hook = (work.parents[1], f" --hook {ed.hook['id']}") if ed.hook else (work, "")
    return f"{whisper_command(str(ed.path), str(root), len(takes))} --redo-words {','.join(takes)}{hook}"


def whisper_command(edit: str, work: str, audios: int) -> str:
    """The queued words command for a message (SKILL.md: everything that loads Whisper goes
    through whisper_lock.py). `audios`: the takes it will hear, which give its place in the queue."""
    python = r".venv\Scripts\python.exe"
    return (f'{python} "{adpaths.SCHEDULER / "whisper_lock.py"}" --audios {audios} -- {python} '
            f'"{Path(__file__).resolve()}" "{edit}" --work "{work}" --stages words,overlay')


def audio_with_reuse(ed: adlib.Edit, work: Path, cache: Path | None) -> None:
    """stage_audio + the "audio" section of the reuse report (48 kHz take audio)."""
    with media_cache.reuse_scope(work, "audio", adlib.log):
        stage_audio(ed, work, cache)


def run_build(main_ed: adlib.Edit, root: Path, versions: list[str], stages: list[str], args,
              turns: BuildTurns | None = None) -> None:
    turns = turns or BuildTurns()             # no description: times only, no render slot
    # <root>/cache is the per-folder cache of builds before the shared one: still read (legacy
    # entries hit and are promoted), never written for words, audio and plates (those go to
    # media_cache.root()). Only --blocks writes there, in <root>/cache/blocks/: blocks are made of
    # this workspace's UI frames, and hooks share them through the root.
    cache = root / "cache"
    cache_only = bool(getattr(args, "no_whisper", False))
    # --blocks reaches stage_base/stage_compose only when on, so a call without it keeps the
    # historical signatures (tests replace stage_base with a 3-argument stand-in).
    block_mode = {"blocks": True} if getattr(args, "blocks", False) else {}
    compose_cache = {"cache": cache} if block_mode else {}
    # sources.<id>.kind "scene3d": rendered once per run, with the main edit and its words.json, right
    # before the FIRST RENDER STAGE of the run, whichever it is (base, frames or compose, in the order
    # --stages gives), never only before base: after the first render turn the build keeps a queue seat
    # between stages (BuildTurns), and a room asked from behind that seat would wait for the build itself
    # (ensure_scene3d). A run without base (--stages frames,compose) still leaves the room video at the
    # source's path, the file the tools after a build read (color_preview.py, layout_test.py, capface.py);
    # a run without a render stage (words, overlay) never asks for it. Hooks show the same room video.
    # "rendered": what ensure_scene3d returned (with the CC BY credits of each room, written next to
    # every delivery after compose); a stand-in that returns None leaves no credits.
    scenes = {"done": not any(s.kind == "scene3d" for s in main_ed.sources.values()), "rendered": []}

    def scenes_ready() -> None:
        if not scenes["done"]:
            scenes["done"] = True
            scenes["rendered"] = ensure_scene3d(main_ed, root / "words.json") or []

    def refuse_synthetic(ed: adlib.Edit, work: Path, asked: list[str]) -> None:
        why = synthetic_refusal(ed, work, asked, bool(getattr(args, "allow_synthetic_words", False)))
        if why:
            raise SystemExit(why)

    for v in versions:
        ed = main_ed if v == "main" else adlib.load_edit(args.edit, hook=v)
        work = root if v == "main" else root / "hooks" / v
        work.mkdir(parents=True, exist_ok=True)
        label = "" if v == "main" else f" [hook {v}]"
        adlib.log(f"{ed.data.get('title')}{label}: {len(ed.takes)} takes, {ed.total_frames} frames ({ed.total:.2f} s)")
        adcolor.check(ed)                # before Whisper and any render: a wrong colour costs nothing
        if "compose" in stages and getattr(args, "range", None) is None:
            for warning in old_delivery_warnings(ed, args.output, args.cover_output):
                adlib.log(f"! {warning}")
        if any(s.kind == "site" for s in ed.sources.values()) and set(stages) & {"overlay", "base", "frames", "compose"}:
            ensure_sites(ed)
        preview_range = getattr(args, "range", None)
        if preview_range is not None:
            # --range: words, overlay and audio run as usual (cached); base, frames and compose
            # become one render of the interval, which never touches the full-video outputs
            for st in stages:
                if st in RENDER_STAGES:
                    continue
                adlib.log(f"--- {st}{label}")
                turns.begin(f"{st}{label}", render=False)
                {"words": lambda: words_and_width(ed, work, cache, cache_only), "overlay": lambda: stage_overlay(ed, work),
                 "audio": lambda: audio_with_reuse(ed, work, cache)}[st]()
                turns.end()
            if RENDER_STAGES.intersection(stages):
                refuse_synthetic(ed, work, ["base"])          # a preview is no delivery: only an N7 room is refused
                scenes_ready()
                adlib.log(f"--- range {preview_range}{label}")
                turns.begin(f"range {preview_range}{label}", render=True)
                started = time.perf_counter()
                render_range(ed, work, cache, preview_range, args.workers)
                turns.end()
                adlib.log(f"range{label}: {time.perf_counter() - started:.2f} s")
            continue
        for st in stages:
            if st in RENDER_STAGES:
                refuse_synthetic(ed, work, stages)
                scenes_ready()
            adlib.log(f"--- {st}{label}")
            turns.begin(f"{st}{label}", render=st in RENDER_STAGES)
            receipt_before = file_stamp(work / ".build-cache" / f"{st}.json")
            started = time.perf_counter()
            if st == "words":
                words_and_width(ed, work, cache, cache_only)
            elif st == "overlay":
                stage_overlay(ed, work)
            elif st == "base":
                stage_base(ed, work, cache, **block_mode)
            elif st == "audio":
                audio_with_reuse(ed, work, cache)
            elif st == "frames":
                # hooks copy the main version's identical frames; with --blocks the main version
                # copies its own previous ones (frames.js checks page code and browser first)
                stage_frames(ed, work, args.workers, reuse=root if v != "main" else (work if block_mode else None))
            elif st == "compose":
                stage_compose(ed, work, args.overwrite, args.output, args.cover_output, **block_mode, **compose_cache)
                if scenes["rendered"]:
                    write_scene3d_credits(ed, output_paths(ed, args.output, args.cover_output)[0], scenes["rendered"])
            turns.end()
            elapsed = time.perf_counter() - started
            note_stage_time(work, st, receipt_before, elapsed, ed.total_frames, bool(block_mode))
            adlib.log(f"{st}{label}: {elapsed:.2f} s")


TIMES_FILE = "times.json"
TIMED_STAGES = ("base", "audio", "frames", "compose")


def note_stage_time(work: Path, stage: str, receipt_before, seconds: float, frames: int, blocks: bool) -> None:
    """<work>/.build-cache/times.json: how long the last REBUILD of each heavy stage took (the stage
    saved a new receipt; a reuse does not count), the time basis of build.py --plan."""
    if stage not in TIMED_STAGES:
        return
    after = file_stamp(work / ".build-cache" / f"{stage}.json")
    if after is None or after == receipt_before:
        return
    path = work / ".build-cache" / TIMES_FILE
    try:
        times = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(times, dict):
            times = {}
    except (OSError, UnicodeError, ValueError):
        times = {}
    times[stage] = {"seconds": round(seconds, 2), "frames": frames, "blocks": blocks,
                    "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    write_json(path, times)


def select_versions(ed: adlib.Edit, spec: str | None) -> list[str]:
    """['main', <hook ids>...] in edit order, filtered by --hook (unknown ids are errors)."""
    allv = ["main", *ed.hook_ids]
    if not spec:
        return allv
    want = [x.strip() for x in spec.split(",") if x.strip()]
    unknown = [x for x in want if x not in allv]
    if unknown:
        raise SystemExit(f"--hook: unknown version(s) {', '.join(unknown)}; this edit has {', '.join(allv)}")
    return [v for v in allv if v in want]


if __name__ == "__main__":
    main()
