"""Viewer-side review of a built vertical ad. Writes PNG sheets and two JSON files into WORK/review.

- sheet.png: 2 fps contact sheet with the zones covered by the platform interface of every
  destination of the edit tinted red (zones.py; Reels, Meta Ads, TikTok, Shorts by default);
- cuts.png: the 16 frames around every take boundary (head turns toward the director, jump cuts);
- compare.png: reference frames next to ours at --compare times (optional);
- loudness/true peak, frame count, BT.709 tags;
- voice: every take is re-transcribed ON ITS OWN (window out..out_end of voice.wav) and diffed
  against its approved text. Numbers are spelled out on both sides (spoken_tokens). Heard words
  25 dB or more under the median word level of the take (raw audio) are background voice: they
  leave the comparison and are listed apart (takes[].background, voiceBackground; a warning when
  the caption carries one, none when captions.dropBackground took it out: droppedFromCaption).
  Known spoken elisions (pra/para, "usa assim"/"usa sim", short articles/prepositions) are not
  problems but go to the listening queue. The recognition is
  cached by the hash of the exact voice.wav samples of the take (shared cache, media_cache.py):
  a caption-only change redoes the comparison without Whisper, and a new cut or new audio
  re-transcribes only the takes whose samples changed (report key voiceRecognition);
- cut edges: off-camera speech (below the presenter level) within 0.25 s of a cut in the raw;
- cover: warns when cover.at falls inside a UI entry/exit animation (non-blocking);
- composition: unexpected black frames and an overlay that lags the base by one frame;
- safe zones (warnings): captions, UI cards, the CTA and end-card text that stay inside a zone of
  a selected destination for 0.2 s or more, measured on the overlay page itself (rects.json from
  the frames stage, or a probe-only pass of frames.js, a few seconds);
- rhythm (warnings): UI entries closer than 1.2 s on average, or more than 4 s without any visual
  event (cut, glitch, UI entry or change; caption changes do not count) before the end card;
- caption background (warnings): caption groups over a light or busy background of base.mp4,
  with a suggestion (outline, another y, a box behind each word; capcontrast.py);
- style (warnings): more than 2 glitch windows;
- colour per take: mean luma, % clipped blacks/whites, mean saturation, takes that deviate from
  the median (shot matching) or clip (warnings), measured on base.mp4 (the graded plate); takes
  that show a screen source (sources.<id>.kind "screen") are measured but stay out of the median
  and the warnings;
- audio: integrated LUFS and true peak of the delivery (problem when off target) and the gap
  between the voice bus and the ducked music bus while the voice is active (warning under 18 dB).

Outputs: review/review.json (report) and review/listen.json (clipforge.listening-queue v1, the
items a human must listen to). review/listen-decisions.json (clipforge.listening-decisions v1,
written by the ClipForge API) marks items as resolved.

usage: .venv/Scripts/python.exe verticalad/scripts/revisao/review.py EDIT.json --work DIR
       [--video OUT.mp4] [--reference REF.mp4 --compare 2.5:7.0,8.6:5.6] [--no-transcribe]
       [--summary] [--destinations reels,tiktok] [--hook ID]
--summary prints only a compact QC table (the full log goes to review/review.log); the same data
is in review.json (keys safeZones, captionFace, rhythm, style, color, audio; pageText when a take shows a
site page through overlay.data: overlay elements over the site's text, pagetext.py). --hook reviews a hook version
(folder WORK/hooks/<id>, delivery with the hook suffix).
Without --video the reviewed MP4 is the last delivery the build wrote for WORK (the compose
receipt stems/stems.json, so `build.py --output 002...` is reviewed as 002), else edit.json `output`.
"""
from __future__ import annotations

import argparse
import contextlib
import difflib
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import wave
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import adlib
import media_cache
import media_tools
import module_home
import speech
from bgvoice import (BACKGROUND_DB, BACKGROUND_MIN_WORDS, BACKGROUND_SLACK, BACKGROUND_STEP,  # noqa: F401
                     background_flags, word_level, word_levels)
import qc
import safearea
import zones
from ad_delivery import delivered_path
from ad_files import take_source as build_take_source
from ad_sound import bus_filter, mix_settings, wav_samples
from ad_timing import load_timing
from take_speech import WHISPER_TAG, valid_cached_words
from build_cache import input_key, tool_stamp

# Reels-only mask of the sheets before destinations existed (== zones.mask_filter(["reels"])); the
# sheets now use zones.mask_filter(<edit destinations>).
MASK = ("drawbox=x=0:y=0:w=1080:h=220:color=red@0.28:t=fill,drawbox=x=0:y=1500:w=1080:h=420:color=red@0.28:t=fill,"
        "drawbox=x=940:y=1000:w=140:h=500:color=red@0.28:t=fill")
RENDERER = module_home.MODULE_DIR / "renderer"

QUEUE_SCHEMA = "clipforge.listening-queue"
DECISIONS_SCHEMA = "clipforge.listening-decisions"
KINDS = ("caption", "elision", "cut-edge", "cover")
# Take part of the item id when the item belongs to no take (the cover). Take ids match
# ^[A-Za-z0-9_-]{1,32}$, so "_" keeps the id shape <take>:<kind>:<n> parseable.
NO_TAKE = "_"

TAKE_SIMILARITY_MIN = 0.8      # below this (after elisions) a take is an automatic problem
TAKE_PAD = 0.12                # seconds of voice.wav kept around each take when re-transcribing
# Silence added around each take clip, one decoding per value until one matches the approved
# text. Whisper drops the first words of a clip unpredictably: with 0.5 s it lost "É" of Cygana R6,
# with none it lost "vai para" of R5. A second decoding is only run when the first one diverges,
# and the decoding closest to the text is kept, so a real divergence (dictation, wrong take,
# elision) still has to show up in both to be reported.
WHISPER_SILENCES = (0.5, 0.0)
ITEM_CONTEXT = 0.3             # seconds added around a caption/elision item for playback
EDGE_WINDOW = 0.25             # off-camera speech closer than this to a cut becomes a cut-edge item
EDGE_STEP = 0.05               # envelope step for the cut-edge check (dictation onsets are ~50 ms)
# Background voice (Cygana react 07/12): the director's «Localização», at -54 dB, went into
# Sabrina's line. Heard words this far under the median word level of the take are «fundo». The
# measure lives in bgvoice.py, shared with the words stage (captions.dropBackground).

# ---------------------------------------------------------------- caption comparison (pure)

# Short articles/prepositions that Whisper (and the speaker) insert or drop without changing the
# line: "É essa decisão" is heard as "É essa a decisão", "vai para a pessoa" as "vai pra pessoa".
# A divergence made only of these words is an elision, never an automatic problem.
FUNCTION_WORDS = frozenset({
    "a", "o", "as", "os", "um", "uma", "de", "do", "da", "dos", "das", "em", "no", "na", "nos", "nas",
    "pra", "pro", "pras", "pros", "para", "por", "pelo", "pela", "e",
})
# Spoken variants of the same words (canonical first). Applied to whole token sequences, longest
# phrase first; "usa sim" only maps to "usa assim" with its verb, "sim" alone stays a word.
ELISIONS = (
    (("usa", "assim"), ("usa", "sim")),
    (("está",), ("tá",)),
    (("estou",), ("tô",)),
    (("estamos",), ("tamo",)),
    (("você",), ("cê",)),
)
_VARIANTS = sorted(((var, canon) for canon, var in ELISIONS), key=lambda p: -len(p[0]))


# ---------------------------------------------------------------- numbers (pt-BR)
# The caption writes "30", "R$ 1.500" and "30%"; Whisper writes "trinta" or "30" as it likes. Both
# sides are spelled out before the comparison, so a number in digits is never a divergence by
# itself (IRISAC 09/12: R5 "Dá 30." x "dá... trinta" was an automatic PROBLEM, similarity 0.12).

_UNITS = ("zero", "um", "dois", "três", "quatro", "cinco", "seis", "sete", "oito", "nove", "dez", "onze", "doze",
          "treze", "catorze", "quinze", "dezesseis", "dezessete", "dezoito", "dezenove")
_TENS = ("", "", "vinte", "trinta", "quarenta", "cinquenta", "sessenta", "setenta", "oitenta", "noventa")
_HUNDREDS = ("", "cento", "duzentos", "trezentos", "quatrocentos", "quinhentos", "seiscentos", "setecentos",
             "oitocentos", "novecentos")
_SCALES = ((10 ** 9, "bilhão", "bilhões"), (10 ** 6, "milhão", "milhões"), (1000, "mil", "mil"))
# Spoken variants of number words mapped to the form spell_number writes (gender, spelling).
NUMBER_VARIANTS = {"duas": "dois", "uma": "um", "quatorze": "catorze", "cinqüenta": "cinquenta",
                   **{h[:-2] + "as": h for h in _HUNDREDS[2:]}}
SCALE_WORDS = frozenset({"mil", "milhão", "milhões", "bilhão", "bilhões"})
_PUNCT_L = "\"'«“‘(¿¡["
_PUNCT_R = ".,;:!?…\"'»”’)]"
_THOUSANDS = re.compile(r"^\d{1,3}(?:\.\d{3})+(?:,\d+)?$")
_PLAIN = re.compile(r"^\d+(?:,\d+)?$")
_HOURS = re.compile(r"^(\d{1,2})h$", re.I)


def _below_1000(n: int) -> list[str]:
    if n < 20:
        return [_UNITS[n]]
    if n == 100:
        return ["cem"]
    c, r = divmod(n, 100)
    out = [_HUNDREDS[c]] if c else []
    if r:
        if out:
            out.append("e")
        if r < 20:
            out.append(_UNITS[r])
        else:
            t, u = divmod(r, 10)
            out += [_TENS[t]] + (["e", _UNITS[u]] if u else [])
    return out


def spell_number(n: int) -> list[str]:
    """Words of a whole number in pt-BR, 0 to 999 999 999 999 ("mil e quinhentos",
    "dois mil e vinte e três", "um milhão e cem"). Masculine forms; "e" joins the last group
    when it is under 100 or a round hundred, as it is spoken."""
    if n < 1000:
        return _below_1000(n)
    out, rest = [], n
    for size, one, many in _SCALES:
        q, rest = divmod(rest, size)
        if q:
            out += ([] if (q == 1 and size == 1000) else spell_number(q)) + [one if q == 1 else many]
    if rest:
        if rest < 100 or rest % 100 == 0:
            out.append("e")
        out += _below_1000(rest)
    return out


def _number_value(piece: str) -> tuple[int, str | None] | None:
    """(whole part, decimal digits or None) of '30', '1.500', '2,5', '1.500,00'; None otherwise."""
    if _THOUSANDS.match(piece) or _PLAIN.match(piece):
        whole, _, dec = piece.replace(".", "").partition(",")
        if len(whole) > 12:
            return None
        return int(whole), (dec or None)
    return None


def _spell_value(whole: int, dec: str | None) -> list[str]:
    out = spell_number(whole)
    if dec is not None and int(dec):
        out += ["vírgula"] + spell_number(int(dec))
    return out


def _money(whole: int, dec: str | None, scale: list[str]) -> list[str]:
    """R$ amounts as spoken: "um real", "dois reais", "mil reais", "dois milhões de reais",
    "um real e cinquenta centavos", "cinquenta centavos" (scale = a "mil"/"milhões" written after
    the number in the caption)."""
    cents = int(dec[:2].ljust(2, "0")) if dec else 0
    out = []
    if whole or not cents:
        out = spell_number(whole) + scale
        if scale and scale[-1] != "mil":
            out += ["de", "reais"]
        else:
            out.append("real" if whole == 1 and not scale else "reais")
    if cents:
        out += (["e"] if out else []) + spell_number(cents) + ["centavo" if cents == 1 else "centavos"]
    return out


def _clean(piece: str) -> str:
    return piece.lstrip(_PUNCT_L).rstrip(_PUNCT_R)


def spoken_tokens(raws: list[str]) -> list[tuple[int, str]]:
    """(index of the raw word, normalised token) for a list of raw words (caption tokens or Whisper
    words; a raw word with spaces is split). Numbers are spelled out: '30' -> trinta, '1.500' -> mil e
    quinhentos, 'R$ 30' / 'R$30' -> trinta reais, '30%' / '30 %' -> trinta por cento, '19h' ->
    dezenove horas; feminine and variant number words map to the same forms ('duas' -> dois).
    Everything else goes through speech.norm, as before."""
    pieces = [(i, p) for i, raw in enumerate(raws) for p in raw.split()]
    out: list[tuple[int, str]] = []

    def emit(i, words):
        for w in words:
            t = speech.norm(w)
            if t:
                out.append((i, NUMBER_VARIANTS.get(t, t)))

    n = 0
    while n < len(pieces):
        i, p = pieces[n]
        core, money = _clean(p), False
        if core.upper().startswith("R$"):
            rest = core[2:]
            if not rest and n + 1 < len(pieces) and _number_value(_clean(pieces[n + 1][1])):
                n += 1
                i, p = pieces[n]
                rest = _clean(p)
            if _number_value(rest):
                core, money = rest, True
        pct = core.endswith("%")
        val = _number_value(core[:-1] if pct else core)
        if val is None:
            hours = _HOURS.match(core)
            emit(i, spell_number(int(hours.group(1))) + ["horas"] if hours else [p])
            n += 1
            continue
        whole, dec = val
        nxt = _clean(pieces[n + 1][1]).lower() if n + 1 < len(pieces) else ""
        if money:
            scale = []
            if nxt in SCALE_WORDS:
                scale, n = [nxt], n + 1
            emit(i, _money(whole, dec, scale))
        else:
            if not pct and nxt == "%":
                pct, n = True, n + 1
            emit(i, _spell_value(whole, dec) + (["por", "cento"] if pct else []))
        n += 1
    return out


def norm_tokens(text: str) -> list[str]:
    """Normalised words of a caption or transcript ('|' and '*' marks and punctuation removed,
    numbers spelled out: spoken_tokens)."""
    return [t for _, t in spoken_tokens(text.replace("|", " ").replace("*", " ").split())]


def canonical(tokens: list[str]) -> list[str]:
    """Tokens with spoken variants mapped to their canonical form and function words dropped."""
    out, i = [], 0
    while i < len(tokens):
        for var, canon in _VARIANTS:
            if tuple(tokens[i:i + len(var)]) == var:
                out.extend(canon); i += len(var)
                break
        else:
            out.append(tokens[i]); i += 1
    return [t for t in out if t not in FUNCTION_WORDS]


def is_elision(expected: list[str], heard: list[str]) -> bool:
    """True when two token spans differ only by known elisions. At most two function words may
    differ, so a whole missing phrase of short words is still reported as a caption divergence."""
    if expected == heard:
        return True
    if canonical(expected) != canonical(heard):
        return False
    fe = [t for t in expected if t in FUNCTION_WORDS]
    fh = [t for t in heard if t in FUNCTION_WORDS]
    sm = difflib.SequenceMatcher(a=fe, b=fh, autojunk=False)
    changed = sum(max(i2 - i1, j2 - j1) for op, i1, i2, j1, j2 in sm.get_opcodes() if op != "equal")
    return changed <= 2


def similarity(expected: list[str], heard: list[str]) -> float:
    """Character similarity of two token lists (same measure the review always used)."""
    return difflib.SequenceMatcher(a="".join(expected), b="".join(heard), autojunk=False).ratio()


def compare_take(expected: list[str], heard: list[str]) -> dict:
    """Diff the approved take text against what was heard.

    Returns {'diffs': [...], 'similarity', 'similarityElided'}. Each diff carries the token ranges
    (e1, e2) / (h1, h2) widened by one equal token of context on each side, so that a phrase rule
    such as "usa assim"/"usa sim" sees its verb and the listener hears the words around the change,
    and 'kind' = 'elision' | 'caption'. similarityElided compares the canonical forms and is the
    per-take problem criterion."""
    sm = difflib.SequenceMatcher(a=expected, b=heard, autojunk=False)
    ops = sm.get_opcodes()
    diffs = []
    for n, (op, i1, i2, j1, j2) in enumerate(ops):
        if op == "equal":
            continue
        e1, e2, h1, h2 = i1, i2, j1, j2
        if n > 0 and ops[n - 1][0] == "equal":
            e1 -= 1; h1 -= 1
        if n + 1 < len(ops) and ops[n + 1][0] == "equal":
            e2 += 1; h2 += 1
        kind = "elision" if is_elision(expected[e1:e2], heard[h1:h2]) else "caption"
        diffs.append({"kind": kind, "e": (e1, e2), "h": (h1, h2), "core": (i1, i2, j1, j2)})
    return {"diffs": diffs, "similarity": round(similarity(expected, heard), 3),
            "similarityElided": round(similarity(canonical(expected), canonical(heard)), 3)}


def words_in_take(words: list[dict], out: float, out_end: float, min_overlap: float = 0.08) -> list[dict]:
    """Whisper words that belong to the take [out, out_end] (output seconds).

    Whisper starts the first word 0.25-0.34 s early (pitfall 3), so a short first word ("Se") can
    have most of its span before the cut: a midpoint rule dropped it in Cygana R4. A word is kept
    when it overlaps the take by min_overlap seconds or by half its duration; a syllable of the
    neighbouring take inside the TAKE_PAD margin overlaps by less and is dropped."""
    kept = []
    for w in words:
        ov = min(w["end"], out_end) - max(w["start"], out)
        if ov >= min_overlap or ov >= 0.5 * max(w["end"] - w["start"], 1e-6):
            kept.append(w)
    return kept


def assign_ids(items: list[dict]) -> list[dict]:
    """Stable ids <take>:<kind>:<n>, n = order by start time inside the same take and kind."""
    items = sorted(items, key=lambda it: (it["start"], it["end"], KINDS.index(it["kind"])))
    seen: dict[tuple, int] = {}
    for it in items:
        key = (it["take"] or NO_TAKE, it["kind"])
        n = seen.get(key, 0); seen[key] = n + 1
        it["id"] = f"{key[0]}:{key[1]}:{n}"
    return items


# ---------------------------------------------------------------- listening decisions (pure)

def validate_decisions(doc) -> list[dict]:
    """Validate clipforge.listening-decisions v1. Invalid files are rejected, never repaired: the
    API is the only writer, so a malformed file means something else touched it."""
    if not isinstance(doc, dict) or doc.get("schema") != DECISIONS_SCHEMA or doc.get("version") != 1:
        raise ValueError(f"listen-decisions.json must declare schema '{DECISIONS_SCHEMA}' version 1")
    decs = doc.get("decisions")
    if not isinstance(decs, list):
        raise ValueError("listen-decisions.json: 'decisions' must be a list")
    for i, d in enumerate(decs):
        if not isinstance(d, dict) or not isinstance(d.get("itemId"), str) or not d["itemId"]:
            raise ValueError(f"listen-decisions.json: decision {i} needs a non-empty itemId")
        if d.get("decision") not in ("confirmed", "replace-caption"):
            raise ValueError(f"listen-decisions.json: decision {i} has unknown decision {d.get('decision')!r}")
        if d["decision"] == "replace-caption":
            c = d.get("caption")
            if not isinstance(c, str) or not c.strip() or len(c) > 120:
                raise ValueError(f"listen-decisions.json: decision {i} replace-caption needs a caption of 1-120 chars")
        for key in ("expected", "heard"):
            if d.get(key) is not None and not isinstance(d[key], str):
                raise ValueError(f"listen-decisions.json: decision {i} {key} must be a string or null")
    return decs


def _contains(tokens: list[str], sub: list[str]) -> bool:
    return bool(sub) and any(tokens[i:i + len(sub)] == sub for i in range(len(tokens) - len(sub) + 1))


def apply_decisions(items: list[dict], decisions: list[dict], take_texts: dict[str, str]) -> list[dict]:
    """Set item['resolved'] from the LAST decision per itemId (the list only grows):
    - confirmed: resolved only while expected/heard are still the ones the human listened to;
    - replace-caption: same expected/heard check, AND the new caption is already in edit.json (the
      Skill re-render put it there); the API never edits edit.json itself.

    Ids <take>:<kind>:<n> are renumbered on every run, so when an item disappears the next one in
    the same take inherits its id. The expected/heard match is what ties a decision to the audio
    the human actually heard; without it a never-heard item would come out resolved. The C# API
    applies the same rule."""
    last = {}
    for d in decisions:
        last[d["itemId"]] = d
    for it in items:
        d = last.get(it["id"])
        ok = False
        same_texts = bool(d) and d.get("expected") == it.get("expected") and d.get("heard") == it.get("heard")
        if d and d["decision"] == "confirmed":
            ok = same_texts
        elif d and d["decision"] == "replace-caption" and same_texts:
            want = norm_tokens(d["caption"])
            texts = [take_texts[it["take"]]] if it.get("take") in take_texts else list(take_texts.values())
            ok = any(_contains(norm_tokens(t), want) for t in texts)
        it["resolved"] = bool(ok)
    return items


def write_json_atomic(path: Path, obj) -> None:
    """tmp file in the same folder + os.replace, so the API never reads a half-written queue."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=1)
            f.write("\n")
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


# ---------------------------------------------------------------- cut edges (pure)

def edge_offscreen(env: np.ndarray, cut: int, side: str, floor: float, threshold: float,
                   step: float = EDGE_STEP, window: float = EDGE_WINDOW, min_run: int = 2):
    """Distance (s) from the cut to the nearest off-camera speech OUTSIDE the take, and its level.

    Off-camera speech = at least `min_run` consecutive envelope steps (100 ms) at a speech-like
    level (>= floor) but below the presenter threshold; the run must START within `window` of the
    cut and may continue past it. A single quiet step is a breath or the room tail (AtomX H).
    `cut` is the envelope index of the cut; side 'start' looks before it, 'end' after it. Levels at
    or above the threshold are the presenter and are ignored."""
    d = -1 if side == "start" else 1
    first = cut - 1 if side == "start" else cut
    n = int(round(window / step))

    def band(i):
        return 0 <= i < len(env) and floor <= env[i] < threshold

    for k in range(n):
        i = first + d * k
        if all(band(i + d * r) for r in range(min_run)):
            return round(k * step, 2), float(env[i])
    return None


# ---------------------------------------------------------------- frames (pure)

SMALL_W, SMALL_H = 108, 192     # 1/10 of 1080x1920: enough for mean levels and frame matching


def premultiplied(ov: np.ndarray) -> np.ndarray:
    """Premultiplied RGBA uint8 (as decode_overlay returns it) -> floats in 0..1 (N, H, W, 4)."""
    return ov.astype(np.float32) / 255.0


def composite(base: np.ndarray, ovp: np.ndarray) -> np.ndarray:
    """What the compose stage should produce: premultiplied overlay over the base (floats 0..1)."""
    return ovp[..., :3] + (1.0 - ovp[..., 3:4]) * base


def black_frames(out_mean, expected_mean, dark: float = 0.01, lit: float = 0.03) -> list[int]:
    """Output frames that are black (mean level < dark) where base + overlay predict a visible
    picture (mean > lit). Black intro/end plates with a transparent overlay are expected black."""
    om, em = np.asarray(out_mean), np.asarray(expected_mean)
    return [int(i) for i in np.nonzero((om < dark) & (em > lit))[0]]


SYNC_OFFSETS = (-2, -1, 1, 2)


def overlay_sync(out: np.ndarray, base: np.ndarray, ovp: np.ndarray, skip: set[int] | None = None,
                 ratio: float = 0.8, margin: float = 0.0015) -> dict:
    """Which overlay frame does each output frame show?

    Output frame N should be base N + overlay N. When base N + overlay N+k (k in -2..2, k != 0)
    explains it clearly better (error < ratio x the on-time error and at least `margin` lower),
    frame N is out of sync: k = -1 is the "overlay one frame late" of the Shiva Labs 001 compose,
    a -1 followed by +1 is a repeated then skipped UI frame. Frames where the overlay does not
    change give equal errors and can never be flagged. `skip` holds the glitch windows, where the
    compose distorts the base on purpose."""
    skip = skip or set()
    n = len(out)
    desync = []

    def err(o, p):
        # mean levels removed: H.264 darkens dark tones a little, and during a fade-out a darker
        # prediction (the NEXT, more faded overlay frame) then fit better than the right one in a
        # clean compose (Shiva Labs intro). Structure (cards moving, text appearing) still decides.
        return float(np.abs((o - o.mean()) - (p - p.mean())).mean())

    for i in range(n):
        if i in skip:
            continue
        o = out[i]
        e0 = err(o, composite(base[i], ovp[i]))
        best_k, best_e = 0, e0
        for k in SYNC_OFFSETS:
            j = i + k
            if 0 <= j < n:
                e = err(o, composite(base[i], ovp[j]))
                if e < best_e:
                    best_k, best_e = k, e
        if best_k and best_e < ratio * e0 and e0 - best_e >= margin:
            desync.append({"frame": i, "offset": best_k})
    late = [d["frame"] for d in desync if d["offset"] < 0]
    return {"desync": desync, "late": late, "early": [d["frame"] for d in desync if d["offset"] > 0]}


def motion_at(frames: np.ndarray, f: int, thr: float = 0.06) -> tuple[float, float]:
    """Fraction of pixels changing by more than thr between f-1->f and f->f+1."""
    def frac(a, b):
        return float((np.abs(frames[b] - frames[a]).max(axis=-1) > thr).mean())
    return frac(f - 1, f), frac(f, f + 1)


def cover_animating(before: float, after: float, limit: float) -> bool:
    """Something is still moving through the cover frame when BOTH neighbours differ: a frame where
    an animation just ended (or a new one starts right after) is a settled, usable cover."""
    return min(before, after) > limit


# ---------------------------------------------------------------- media helpers

def decode_small(args: list[str], channels: int, pre: str = "") -> np.ndarray:
    pix = {3: "rgb24", 4: "rgba"}[channels]
    r = subprocess.run(["ffmpeg", "-v", "error", *args, "-vf", f"{pre}scale={SMALL_W}:{SMALL_H}:flags=area,format={pix}",
                        "-f", "rawvideo", "-pix_fmt", pix, "-"], capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg decode failed: {r.stderr.decode('utf-8', 'replace')[-800:]}")
    a = np.frombuffer(r.stdout, np.uint8)
    size = SMALL_W * SMALL_H * channels
    if len(a) % size:
        raise RuntimeError("ffmpeg returned a partial frame")
    return a.reshape(-1, SMALL_H, SMALL_W, channels)


def decode_overlay(ov: Path, fps: int, frames: int) -> np.ndarray:
    # The PNG sequence may mix rgb24 (fully opaque frames) and rgba; decoding to rgba makes the
    # opaque ones alpha=255. Colours are premultiplied BEFORE the 10x downscale: averaging straight
    # alpha bleeds the colour of transparent pixels into soft edges and fades, and a clean compose
    # then looked one frame early (Shiva Labs intro fade). The frame count is checked so a decoder
    # hiccup cannot shift indexes.
    a = decode_small(["-framerate", str(fps), "-start_number", "0", "-i", str(ov / "o_%04d.png")], 4,
                     pre="format=rgba,premultiply=inplace=1,")
    if len(a) != frames:
        raise RuntimeError(f"decoded {len(a)} overlay frames from {ov}, expected {frames}")
    return a


PNG_COLOR = {0: "gray", 2: "rgb24", 3: "pal8", 4: "gray-alpha", 6: "rgba"}


def png_color_type(path: Path) -> str:
    """Colour type from the PNG IHDR chunk (byte 25), without decoding the image."""
    with open(path, "rb") as f:
        head = f.read(26)
    if len(head) < 26 or head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        raise ValueError(f"{path} is not a PNG")
    return PNG_COLOR.get(head[25], f"type{head[25]}")


def format_switches(ov: Path, frames: int) -> list[int]:
    """Frames where the overlay PNG pixel format changes (rgb24 <-> rgba). Chrome writes fully
    opaque frames as rgb24; at each switch FFmpeg reconfigures the compose graph and, racily,
    repeats/skips an overlay frame or emits a black one (Lote 30-11)."""
    kinds = [png_color_type(ov / f"o_{i:04d}.png") for i in range(frames)]
    return [i for i in range(1, frames) if kinds[i] != kinds[i - 1]]


def take_source(ed: adlib.Edit, tid: str) -> Path:
    """Raw media of a take: v2 edits name a source per take, v1 edits have one `source`."""
    d = ed.data
    if "sources" in d:
        t = next(t for t in d["takes"] if t["id"] == tid)
        return ed.rel(d["sources"][t["source"]]["file"])
    return ed.rel(d["source"])


def glitch_frames(timing: dict, fps: int) -> set[int]:
    s = set()
    for a, b in timing.get("glitch", []):
        s.update(range(int(a * fps) - 1, int(np.ceil(b * fps)) + 2))
    return s


# ---------------------------------------------------------------- checks

def check_voice(ed, work: Path, rv: Path, problems: list, items: list, report: dict):
    a, sr = speech.read_wav(work / "voice.wav")
    hot, lang = ed.data.get("hotwords", ""), ed.data.get("language", "pt")
    takes, all_exp, all_heard = [], [], []
    recognition = {"reused": [], "transcribed": [], "equivalent": []}
    shown = shown_caption_words(ed, work)
    for k in ed.takes:
        if k.audio != "voice":
            continue  # B-roll ("ambient"/"mute"): no approved text to compare
        # Each take alone: one pass over the whole voice.wav skipped the AtomX hook after 2 s of
        # intro silence and raised a false alarm.
        exp_raw = speech.parse_marked_text(k.text)
        # one entry per spoken token: "R$ 1.500" is 4 tokens that keep the index of their caption word
        exp_words = [{"text": exp_raw[i]["text"], "norm": tok, "i": i} for i, tok in spoken_tokens([t["text"] for t in exp_raw])]
        exp = [w["norm"] for w in exp_words]
        i0 = int(round(max(0.0, k.out - TAKE_PAD) * sr))
        clip = TakeClip(a[i0:int(round((k.out_end + TAKE_PAD) * sr))], sr, rv, take_identity(k))
        s0 = i0 / sr
        best = None
        for sil in WHISPER_SILENCES:
            decoded = _decode_take(clip, sil, s0, k, hot, lang)
            cmp = compare_take(exp, [w["norm"] for w in decoded[1]])
            if best is None or cmp["similarityElided"] > best[2]["similarityElided"]:
                best = (*decoded, cmp)
            if not cmp["diffs"]:
                break
        ww, heard_words, cmp = best
        bg = background_of_take(k, ww, a, sr, rv)
        if bg["words"]:
            # background words leave the comparison (and the caption tokens that transcribe them)
            exp_words, heard_words = drop_background(exp_words, heard_words, bg["words"], k.words, shown)
            exp = [w["norm"] for w in exp_words]
            cmp = compare_take(exp, [w["norm"] for w in heard_words])
            for b in bg["words"]:
                where = (" e está na legenda" if b["inCaption"] else
                         " e saiu da legenda (captions.dropBackground)" if b.get("droppedFromCaption") else "")
                media_tools.log(f"take {k.id}: «{b['text']}» em {b['start']:.2f} s é voz de fundo ({b['db']:.0f} dB, "
                                f"{b['below']:.0f} dB sob a voz){where}")
                if b["inCaption"]:
                    report["warnings"].append(f"voz de fundo na legenda do trecho {k.id}: «{b['text']}» em {b['start']:.2f} s, "
                                              f"{b['below']:.0f} dB sob a voz; tire a palavra do text do trecho")
        recognition["transcribed" if clip.transcribed else "reused"].append(k.id)
        if clip.equivalent and not clip.transcribed:
            recognition["equivalent"].append(k.id)
        heard = [w["norm"] for w in heard_words]
        all_exp += exp; all_heard += heard
        bad = not heard or cmp["similarityElided"] < TAKE_SIMILARITY_MIN
        if bad:
            problems.append(f"take {k.id}: voice differs from the approved text (similarity {cmp['similarityElided']:.2f}; dictation or wrong take?)")
        media_tools.log(f"take {k.id} {k.out:6.2f}-{k.out_end:6.2f} sim {cmp['similarity']:.2f} / elided {cmp['similarityElided']:.2f}\n"
                        f"   expected: {' '.join(_unique_text(exp_words))}\n   heard   : {' '.join(w['text'] for w in ww)}")
        hidden = getattr(k, "caption_hidden", False)
        for dif in ([] if hidden else cmp["diffs"]):
            # takes[].caption.hide: no caption to correct, so no caption/elision item to listen to;
            # the similarity above still makes a wrong take or a dictation a problem
            e1, e2 = dif["e"]; h1, h2 = dif["h"]
            times = []
            for w in exp_words[e1:e2]:
                if w["i"] < len(k.words):
                    times += [k.words[w["i"]]["start"], k.words[w["i"]]["end"]]
            times += [x for w in heard_words[h1:h2] for x in (w["start"], w["end"])]
            st = max(k.out, min(times) - ITEM_CONTEXT) if times else k.out
            en = min(k.out_end, max(times) + ITEM_CONTEXT) if times else k.out_end
            expected = " ".join(_unique_text(exp_words[e1:e2]))
            heard_t = " ".join(_dedupe_text(heard_words[h1:h2]))
            note = ("elisão conhecida: confirme ouvindo; não é problema automático" if dif["kind"] == "elision"
                    else "retranscrição diverge da legenda")
            items.append({"kind": dif["kind"], "take": k.id, "start": round(st, 2), "end": round(en, 2),
                          "expected": expected, "heard": heard_t, "note": note})
        takes.append({"id": k.id, "out": round(k.out, 3), "end": round(k.out_end, 3),
                      "expected": " ".join(_unique_text(exp_words)), "heard": " ".join(w["text"] for w in ww),
                      "similarity": cmp["similarity"], "similarityElided": cmp["similarityElided"], "problem": bad,
                      **({"captionHidden": True} if hidden else {}),
                      **({"background": [{**{key: b[key] for key in ("text", "start", "end", "db", "below", "inCaption")},
                                          **({"droppedFromCaption": True} if b.get("droppedFromCaption") else {})}
                                         for b in bg["words"]]} if bg["words"] else {})})

    ratio = similarity(all_exp, all_heard)
    report["voiceSimilarity"] = round(ratio, 3)
    report["takes"] = takes
    report["voiceRecognition"] = recognition
    report["voiceBackground"] = [{"take": t["id"], **b} for t in takes for b in t.get("background", [])]
    same = [t for t in recognition["reused"] if t not in recognition["equivalent"]]
    parts = ([f"reaproveitado: {', '.join(same)} (cache do áudio verificado)"] if same else []) + (
        [f"reaproveitado: {', '.join(recognition['equivalent'])} (áudio equivalente, deslocado ou a ±{NEAR_LSB} LSB)"]
        if recognition["equivalent"] else []) + (
        [f"transcrito: {', '.join(recognition['transcribed'])} (áudio novo)"] if recognition["transcribed"] else [])
    if parts:
        media_tools.log("reconhecimento de voz: " + " · ".join(parts))
    media_tools.log(f"voice similarity (all takes, concatenated): {ratio:.2f}")


def take_levels(k, ww: list[dict], voice: np.ndarray, sr: int, rv: Path) -> list:
    """Level of every heard word, measured on the RAW audio of the take (the voice chain of
    voice.wav gates and compresses, which shrinks the gap to a background voice); voice.wav when
    the raw file cannot be read."""
    try:
        wav = speech.extract_wav(str(build_take_source(k)), rv / "background16k.wav", k.start, k.end - k.start)
        a, asr = speech.read_wav(wav)
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError):
        a, asr = voice[int(round(k.out * sr)):int(round(k.out_end * sr))], sr
    return word_levels(a, asr, ww, k.out)


def background_of_take(k, ww: list[dict], voice: np.ndarray, sr: int, rv: Path) -> dict:
    """{"median": dB | None, "words": [{"i", "text", "start", "end", "db", "below", "inCaption"}]}:
    heard words BACKGROUND_DB or more under the median word level of the take (voz de fundo)."""
    if len(ww) < BACKGROUND_MIN_WORDS:
        return {"median": None, "words": []}
    levels = take_levels(k, ww, voice, sr, rv)
    med, flags = background_flags(levels)
    words = [{"i": i, "text": ww[i]["text"].strip(), "start": round(ww[i]["start"], 2), "end": round(ww[i]["end"], 2),
              "db": round(levels[i], 1), "below": round(med - levels[i], 1), "inCaption": False}
             for i, f in enumerate(flags) if f]
    return {"median": med, "words": words}


def shown_caption_words(ed, work: Path) -> set | None:
    """captions.dropBackground: {(text, start)} of the words of the words stage's captions.js (the
    words the caption really shows, before caption.hide and fitSafe). None without the field (or
    without the file): every caption token counts as shown, as before."""
    if (ed.data.get("captions") or {}).get("dropBackground") is not True or not (work / "captions.js").exists():
        return None
    return {(w[0], round(w[1], 3)) for g in safearea.read_caps(work / "captions.js") for w in g.get("w", [])}


def drop_background(exp_words: list[dict], heard_words: list[dict], bg: list[dict], take_words: list[dict],
                    shown: set | None = None):
    """Expected and heard tokens without the background words. A caption token is dropped (and the
    word marked inCaption) when it spells a background word and its time (take_words, the build's
    aligned words) falls within BACKGROUND_SLACK s of it: the text then carries the other person's
    word, which is what the editor must fix. `shown` (captions.dropBackground): the (text, start)
    of the words the generated caption really shows; a token missing from it was taken out of the
    caption by the words stage, so the word is marked droppedFromCaption instead of inCaption."""
    idx = {b["i"] for b in bg}
    heard = [h for h in heard_words if h.get("wi") not in idx]
    toks = {b["i"]: [h["norm"] for h in heard_words if h.get("wi") == b["i"]] for b in bg}
    drop = set()
    for b in bg:
        for n, w in enumerate(exp_words):
            if n in drop or w["norm"] not in toks[b["i"]] or w["i"] >= len(take_words):
                continue
            tw = take_words[w["i"]]
            if tw["start"] <= b["end"] + BACKGROUND_SLACK and tw["end"] >= b["start"] - BACKGROUND_SLACK:
                drop.add(n)
                if shown is not None and (tw["text"], round(tw["start"], 3)) not in shown:
                    b["droppedFromCaption"] = True
                else:
                    b["inCaption"] = True
    return [w for n, w in enumerate(exp_words) if n not in drop], heard


class TakeClip:
    """The samples of one take as verified in voice.wav (with TAKE_PAD around it).

    They are cut at whole samples of voice.wav itself (48 kHz: a frame is 1600 samples) and only
    then resampled for Whisper, so a take whose audio did not change keeps its bytes when nothing
    before it moved; slicing a 16 kHz copy of the whole file put the take on another resampling
    phase. `digest` is the key of the recognition cache; `identity` (source content and take
    interval, None without a readable source) finds equivalent earlier clips (NEAR_LSB)."""

    def __init__(self, samples: np.ndarray, sr: int, tmp_dir: Path, identity: list | None = None):
        self.samples = np.ascontiguousarray(samples, dtype=np.float32)
        self.pcm = np.clip(np.round(self.samples * 32768), -32768, 32767).astype("<i2")
        self.sr = sr
        self.tmp_dir = tmp_dir
        self.identity = identity
        self.digest = hashlib.sha256(self.samples.tobytes()).hexdigest()
        self.transcribed = False
        self.equivalent = False
        self._a16 = None

    def audio16(self) -> np.ndarray:
        """The clip at Whisper's rate (speech.SR), resampled by FFmpeg like extract_wav always did."""
        if self._a16 is None:
            if self.sr == speech.SR:
                self._a16 = self.samples
            else:
                fd, name = tempfile.mkstemp(prefix=".voice-take.", suffix=".wav", dir=str(self.tmp_dir))
                os.close(fd)
                src, out = Path(name), Path(name).with_suffix(".16k.wav")
                try:
                    with wave.open(str(src), "wb") as w:
                        w.setnchannels(1); w.setsampwidth(2); w.setframerate(self.sr)
                        w.writeframes(self.pcm.tobytes())
                    self._a16 = speech.read_wav(speech.extract_wav(str(src), out))[0]
                finally:
                    src.unlink(missing_ok=True)
                    out.unlink(missing_ok=True)
        return self._a16


# Equivalent clips. voice.wav runs every take through one stateful chain (afftdn noise tracking,
# gate, compressor) and each take's audio is cut with a 4-decimal -t, so when an earlier take
# changes, a later unchanged take comes back a few samples later and with +-1 LSB differences
# (measured on the build's voice chain: max 1 LSB over the whole take). Bit-exact keys alone would
# re-transcribe every take after the change. A clip of the same take (same source content and
# interval) that matches a stored one within NEAR_LSB after the best shift of up to NEAR_LAG
# samples (0.7 ms at 48 kHz) is the same verified audio for Whisper; a real change (new cut, a
# neighbour's edge inside the TAKE_PAD margin, another gain) is hundreds of LSB away and misses.
NEAR_LAG = 32
NEAR_LSB = 4


def take_identity(k) -> list | None:
    try:
        return [media_cache.source_id(build_take_source(k)), f"{k.start:.4f}", f"{k.end - k.start:.4f}"]
    except (OSError, ValueError, RuntimeError):
        return None


def equivalent_pcm(a: np.ndarray, b: np.ndarray, lag: int = NEAR_LAG, lsb: int = NEAR_LSB) -> bool:
    """True when the int16 clips match within `lsb` after some shift of at most `lag` samples
    (`lag` samples at each end are not compared: a shift moves them out of the other clip)."""
    if abs(len(a) - len(b)) > lag or min(len(a), len(b)) <= 4 * lag:
        return False
    a, b = a.astype(np.int32), b.astype(np.int32)
    for shift in sorted(range(-lag, lag + 1), key=abs):
        x, y = a[max(0, shift):], b[max(0, -shift):]
        n = min(len(x), len(y)) - lag
        if np.abs(x[lag:n] - y[lag:n]).max() <= lsb:
            return True
    return False


def _recognize(clip: TakeClip, silence: float, hot: str, lang: str) -> list[dict]:
    """Whisper words of the clip padded with `silence` s on both sides (seconds of the padded
    clip), from the shared recognition cache when these samples (or an equivalent clip of the same
    take, see NEAR_LSB) were already heard with the same settings. FFmpeg is in the keys because it
    resamples the clip for Whisper."""
    settings = [WHISPER_TAG, clip.sr, speech.SR, f"{silence:.3f}", tool_stamp("ffmpeg"), hot, lang]
    key = input_key("review-voice-v1", clip.digest, *settings)
    rel = Path("review") / key[:2] / f"{key}.json"
    path = media_cache.root() / rel
    words = media_cache.read_words_entry(media_cache.lookup(rel))      # an old default folder is only read
    if valid_cached_words(words):
        return words
    near = None
    if clip.identity is not None:
        folder = Path("review") / "takes" / input_key("review-take-v1", clip.identity, *settings)[:32]
        near = media_cache.root() / folder
        heard = [p for r in (media_cache.root(), *media_cache.legacy_roots()) if (r / folder).is_dir()
                 for p in sorted((r / folder).glob("*.json"))]
        for entry in heard:
            try:
                stored = np.fromfile(entry.with_suffix(".pcm"), dtype="<i2")
            except OSError:
                continue
            words = media_cache.read_words_entry(entry)
            if valid_cached_words(words) and equivalent_pcm(clip.pcm, stored):
                clip.equivalent = True
                media_cache.write_entry_json(path, {"version": 1, "words": words})
                return words
    a16 = clip.audio16()
    pad = np.zeros(int(silence * speech.SR), np.float32)
    words = speech.transcribe(np.concatenate([pad, a16, pad]), hot, lang)
    clip.transcribed = True
    media_cache.write_entry_json(path, {"version": 1, "words": words})
    if near is not None:
        # samples first: an entry is only listed (*.json) once the clip it describes is there
        dest = near / f"{clip.digest[:32]}.pcm"
        tmp = media_cache.temp_for(dest)
        try:
            tmp.write_bytes(clip.pcm.tobytes())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
        media_cache.publish(tmp, dest)
        media_cache.write_entry_json(dest.with_suffix(".json"), {"version": 1, "words": words})
    return words


def _decode_take(clip: TakeClip, silence: float, s0: float, k, hot: str, lang: str):
    """Whisper words of one take clip (output seconds) and their normalised tokens."""
    ww = _recognize(clip, silence, hot, lang)
    for w in ww:
        w["start"] += s0 - silence; w["end"] += s0 - silence
    ww = [w for w in words_in_take(ww, k.out, k.out_end) if speech.norm(w["text"])]
    # one Whisper "word" can hold several tokens ("1.500" spelled out); the words are read as one
    # sequence, so "R$" and "30" in two Whisper words are still "trinta reais"
    heard_words = [{**ww[i], "norm": t, "wi": i} for i, t in spoken_tokens([w["text"] for w in ww])]
    return ww, heard_words


def _unique_text(words: list[dict]) -> list[str]:
    """Caption text of expected tokens, one entry per caption word ("R$ 1.500", spelled as several
    tokens, is shown once)."""
    out, last = [], None
    for w in words:
        if w["i"] != last:
            out.append(w["text"]); last = w["i"]
    return out


def _dedupe_text(words: list[dict]) -> list[str]:
    """Whisper text of the heard span, one entry per Whisper word even if it split into tokens."""
    out, last = [], None
    for w in words:
        if w is last or (last is not None and w["start"] == last["start"] and w["text"] == last["text"]):
            continue
        out.append(w["text"]); last = w
    return out


def edge_offscreen_words(words: list[dict], cut: float, side: str, window: float = EDGE_WINDOW):
    """(distance in s, word) of the off-camera word of a speakers.json nearest to the cut, on its outer
    side and within `window`; a word the cut runs through is at distance 0. None without one."""
    hits = []
    for w in words:
        if w["speaker"] != "offscreen":
            continue
        gap = cut - w["end"] if side == "start" else w["start"] - cut
        outside = w["start"] < cut if side == "start" else w["end"] > cut
        if outside and gap <= window:
            hits.append((round(max(0.0, gap), 2), w))
    return min(hits, key=lambda h: h[0]) if hits else None


def edge_voice(words: list[dict], cut: float, side: str, window: float = EDGE_WINDOW) -> str | None:
    """What the speakers.json has within `window` outside the cut: the presenter's word, or None."""
    lo, hi = (cut - window, cut) if side == "start" else (cut, cut + window)
    w = next((w for w in words if w["speaker"] == "presenter" and w["start"] < hi and w["end"] > lo), None)
    return w["text"] if w else None


def check_cut_edges(ed, rv: Path, items: list, report: dict):
    """Dictation right next to a cut: the presenter's take may carry its first/last syllable.

    Two witnesses: the words a speakers.json of the same raw labels off-camera, and the raw's energy.
    Without a map that covers the cut, the energy decides alone, as before. With one, an alert either
    of them raises goes to the listening queue, and when they disagree the note says what each one
    found: neither is good enough to silence the other (the map misses a voice near its threshold, the
    energy takes a breath or the room for a voice)."""
    import speakers                          # late: it loads the ingest helpers only this check needs
    found = []
    maps: dict[Path, dict | None] = {}
    evidence = {"energy": 0, "speakers": 0, "both": 0}
    for n_take, k in enumerate(ed.takes):
        if k.audio != "voice":
            continue  # no speech in a B-roll take, so no dictation can leak through its cuts
        src = take_source(ed, k.id)
        prev = ed.takes[n_take - 1] if n_take else None
        nxt = ed.takes[n_take + 1] if n_take + 1 < len(ed.takes) else None
        # contiguous takes (AtomX M1 -> M2 at 135.35 s) continue the presenter's own speech: the
        # audio across that cut is not dictation, so that side is not checked
        joined = {"start": prev is not None and take_source(ed, prev.id) == src and abs(prev.end - k.start) < 0.05,
                  "end": nxt is not None and take_source(ed, nxt.id) == src and abs(k.end - nxt.start) < 0.05}
        if not src.exists():
            report.setdefault("warnings", []).append(f"cut edges of {k.id} not checked: {src} missing")
            continue
        if src not in maps:
            maps[src] = speakers.find_map(src, [rv.parent, rv.parent.parent, ed.path.parent])
        smap = maps[src]
        s0 = max(0.0, k.start - 3.0)
        a, sr = speech.read_wav(speech.extract_wav(str(src), rv / "edge16k.wav", s0, (k.end + 3.0) - s0))
        env = speech.envelope(a, sr, EDGE_STEP)
        i0, i1 = int(round((k.start - s0) / EDGE_STEP)), int(round((k.end - s0) / EDGE_STEP))
        inside = env[i0:i1]
        if not len(inside):
            continue
        # presenter level from the take itself; dictation sat ~12 dB under it in every 30/11 raw.
        # The floor (room noise) is a low percentile of the neighbourhood, +12 dB so a fan, the
        # room tail or a breath is not taken for dictation (AtomX H start sat at floor +10).
        # Dictation in the 30/11 raws sat 12-20 dB under the presenter, never 30: anything quieter
        # than presenter - 22 dB is room tone even when the room is very quiet (Pixel R1, -55 dB).
        presenter = float(np.percentile(inside, 80))
        threshold = presenter - 9.0
        floor = max(float(np.percentile(env, 15)) + 12.0, presenter - 22.0)
        for side, cut in (("start", i0), ("end", i1)):
            if joined[side]:
                continue
            hit = edge_offscreen(env, cut, side, floor, threshold)
            t_cut = k.start if side == "start" else k.end
            covered = smap is not None and smap["start"] <= t_cut <= smap["end"]
            word = edge_offscreen_words(smap["words"], t_cut, side) if covered else None
            if not hit and not word:
                continue
            by = "both" if hit and word else "energy" if hit else "speakers"
            evidence[by] += 1
            energy = f"energia: {hit[1]:.0f} dB a {hit[0]:.2f} s, limiar do apresentador {threshold:.0f} dB" if hit else \
                "energia: nenhuma voz abaixo do apresentador ali"
            if word:
                said = f"speakers.json: «{word[1]['text']}» fora de câmera a {word[0]:.2f} s ({word[1]['db']:.0f} dB)"
            elif covered:
                near = edge_voice(smap["words"], t_cut, side)
                said = f"speakers.json: «{near}» é do apresentador" if near else "speakers.json: ninguém fala ali"
            else:
                said = None
            gap, lvl = (word[0], word[1]["db"]) if word else hit
            where = "antes do início" if side == "start" else "depois do fim"
            st, en = (k.out, min(k.out_end, k.out + 0.8)) if side == "start" else (max(k.out, k.out_end - 0.8), k.out_end)
            items.append({"kind": "cut-edge", "take": k.id, "start": round(st, 2), "end": round(en, 2),
                          "expected": None, "heard": f"fala abaixo do apresentador a {gap:.2f} s {where} do corte",
                          "note": (f"possível ditado perto do corte ({lvl:.0f} dB; limiar do apresentador {threshold:.0f} dB): ouça a borda"
                                   if said is None else
                                   f"{'ditado' if by == 'both' else 'os dois sinais discordam'} perto do corte ({said}; {energy}): ouça a borda")})
            found.append(f"{k.id} {side} {gap:.2f}s {lvl:.0f}dB" + ("" if said is None else f" ({by})"))
    report["cutEdges"] = found
    report["cutEdgeEvidence"] = {**evidence, "maps": sorted({str(m["path"]) for m in maps.values() if m})}
    media_tools.log("cut edges near off-camera speech: " + (", ".join(found) or "none"))


def check_cover(ed, work: Path, video: Path, items: list, report: dict, ov_small: np.ndarray | None):
    cover = ed.data.get("cover")
    if not cover:
        return
    at = adlib.resolve(ed, cover["at"])
    f = int(round(at * ed.fps))
    if ov_small is not None:
        frames, src, limit = premultiplied(ov_small), "ov", 0.004
    else:
        # without ov/ the video itself is used: the presenter moves too, so the limit is higher
        lo = max(0, f - 1)
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vf",
                            f"select=between(n\\,{lo}\\,{f + 1}),scale={SMALL_W}:{SMALL_H}:flags=area,format=rgb24",
                            "-fps_mode", "vfr", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
        if r.returncode != 0:
            raise RuntimeError(f"ffmpeg decode failed: {r.stderr.decode('utf-8', 'replace')[-800:]}")
        frames = np.frombuffer(r.stdout, np.uint8).reshape(-1, SMALL_H, SMALL_W, 3).astype(np.float32) / 255.0
        f = f - lo
        src, limit = "video", 0.02
    if f < 1 or f + 1 >= len(frames):
        report["cover"] = {"at": round(at, 3), "frame": int(round(at * ed.fps)), "checked": False}
        return
    before, after = motion_at(frames, f)
    moving = cover_animating(before, after, limit)
    frame_no = int(round(at * ed.fps))
    report["cover"] = {"at": round(at, 3), "frame": frame_no, "source": src, "changeBefore": round(before, 4),
                       "changeAfter": round(after, 4), "animating": moving}
    media_tools.log(f"cover {at:.2f}s (frame {frame_no}, {src}): change before {before:.4f}, after {after:.4f} -> "
                    + ("ANIMATING" if moving else "settled"))
    if moving:
        report.setdefault("warnings", []).append(
            f"cover.at {at:.2f}s (frame {frame_no}) falls inside a UI entry/exit animation; pick a settled frame")
        tk = next((k.id for k in ed.takes if k.out <= at < k.out_end), None)
        items.append({"kind": "cover", "take": None, "start": round(max(0.0, at - 0.5), 2), "end": round(min(ed.total, at + 0.5), 2),
                      "expected": f"capa em {at:.2f} s (quadro {frame_no})", "heard": "interface em animação no quadro da capa",
                      "note": "aviso não bloqueante: confira se a capa mostra o título inteiro" + (f" (dentro do trecho {tk})" if tk else "")})


def check_composition(ed, work: Path, video: Path, timing: dict, problems: list, report: dict, ov_small: np.ndarray | None):
    base_path = work / "base.mp4"
    if ov_small is None or not base_path.exists():
        report["composition"] = {"checked": False, "reason": "needs base.mp4 and ov/ in the work folder"}
        media_tools.log("composition check skipped (base.mp4 or ov/ missing)")
        return
    out = decode_small(["-i", str(video)], 3).astype(np.float32) / 255.0
    base = decode_small(["-i", str(base_path)], 3).astype(np.float32) / 255.0
    n = min(len(out), len(base), len(ov_small))
    out, base, ovp = out[:n], base[:n], premultiplied(ov_small[:n])
    exp_mean = [float(composite(base[i], ovp[i]).mean()) for i in range(n)]
    black = black_frames(out.reshape(n, -1).mean(1), exp_mean)
    sync = overlay_sync(out, base, ovp, glitch_frames(timing, ed.fps) | set(black))
    switches = format_switches(work / "ov", n)
    report["composition"] = {"checked": True, "frames": n, "blackFrames": black, "overlaySync": sync,
                             "pngFormatSwitches": switches}
    desc = ", ".join(f"{d['frame']}({d['offset']:+d})" for d in sync["desync"]) or "none"
    media_tools.log(f"composition: black frames {black or 'none'}; overlay out of sync (frame(offset)): {desc}; "
                    f"PNG rgb24/rgba switches at {switches or 'none'}")
    hint = f" (the ov/ PNGs switch rgb24/rgba at {switches[:8]}: normalise them to rgba and compose again)" if switches else ""
    if black:
        problems.append(f"unexpected black frame(s) {black[:10]} where base + overlay are not black{hint}")
    if sync["desync"]:
        problems.append(f"overlay out of sync with the base at frame(s) {desc} (offset = overlay frame shown - expected; "
                        f"-1 = one frame late){hint}")


# ---------------------------------------------------------------- safe zones, rhythm, style, colour, audio

def load_rects(ed, work: Path, rv: Path, report: dict) -> dict | None:
    """Per-frame rects of every frame (safearea.load_rects, shared with preview.py so both report
    the same overflows); warnings go to report["warnings"]."""
    return safearea.load_rects(ed, work, rv, report["warnings"], RENDERER)


def check_safe_zones(ed, rects: dict | None, dests, report: dict):
    if rects is None:
        report["safeZones"] = {"checked": False, "destinations": list(dests), "reason": "sem rects.json", "violations": []}
        return
    v, lines = safearea.check(ed, rects, dests)
    report["safeZones"] = {"checked": True, "destinations": list(dests), "violations": v}
    report["warnings"] += lines
    media_tools.log(f"safe zones ({', '.join(dests)}): " + (f"{len(v)} overflow(s)" if v else "all inside"))


def check_caption_face(ed, work: Path, rects: dict | None, dests, report: dict, problems: list | None = None,
                       strict: bool = False):
    """Caption over the face or the neck (capface.py, the same check and lines as preview.py),
    plus review/caption-face.png with the boxes of every sample. Warnings only, unless `strict`
    (--strict-caption-face): then a caption over the head or the neck without
    takes[].caption.faceChecked, or a check that could not run, is a problem and the run fails."""
    import capface
    sheet = work / "review" / "caption-face.png"
    sheet.unlink(missing_ok=True)              # a sheet of an earlier run must not pass for this one
    r = capface.check(ed, work, rects, dests, sheet=sheet)
    if r["checked"]:
        import face
        r["detector"] = face.detector_summary(r["takes"])
    report["captionFace"] = r
    report["warnings"] += r["lines"]
    media_tools.log("legenda × rosto: " + (f"{len(r['lines'])} aviso(s)" if r["checked"] else f"não conferida ({r['reason']})"))
    for line in r.get("confirmed") or []:
        media_tools.log(line)
    if strict:
        fails = capface.strict_failures(r)
        r["strict"] = {"failures": fails}
        if problems is not None:
            problems += [f"legenda × rosto (--strict-caption-face): {f}" for f in fails]


def check_caption_contrast(ed, work: Path, rects: dict | None, dests, report: dict):
    """Caption groups over a light or busy background of base.mp4 (capcontrast.py); warnings only."""
    import capcontrast
    try:
        r = capcontrast.check(ed, work, rects, dests)
    except (RuntimeError, OSError, subprocess.CalledProcessError) as e:
        r = {"checked": False, "reason": str(e)[:200], "groups": [], "lines": []}
    report["captionContrast"] = {k: v for k, v in r.items() if k != "lines"}
    report["warnings"] += r["lines"]
    bad = sum(1 for g in r["groups"] if g.get("issue"))
    media_tools.log("legenda × fundo: " + (f"{bad} de {len(r['groups'])} grupo(s) sobre fundo claro ou carregado" if r["checked"]
                                    else f"não conferido ({r['reason']})"))


def check_page_text(ed, rects: dict | None, report: dict):
    """Overlay (ui, cta) over the text of a site shown full screen, for takes whose source has a
    scroll.json in overlay.data (pagetext.check); warnings only, and nothing in review.json for
    edits without a page."""
    import pagetext
    r = pagetext.check(ed, rects)
    if r is None:
        return
    report["pageText"] = r
    report["warnings"] += r["lines"]
    media_tools.log("texto do site × overlay: " + (f"{len(r['hits'])} aviso(s)" if r["checked"] else f"não conferido ({r['reason']})"))


def check_rhythm(ed, work: Path, timing: dict, rects: dict | None, report: dict):
    if rects is not None:
        events, source = qc.unit_events(rects), "rects"
    else:
        tl = work / "overlay" / "timeline.js"
        import preview                     # anchors parser; preview imports no build code
        anchors = preview.anchors_from_timeline(tl.read_text(encoding="utf-8")) if tl.exists() else []
        events, source = qc.anchor_events(timing, anchors), "anchors"
    rep = qc.rhythm(timing, events, source, (ed.data.get("review") or {}).get("rhythm"))
    report["rhythm"] = rep
    report["warnings"] += rep["warnings"]
    media_tools.log(f"rhythm ({source}): {rep['events']} events, UI entries every {rep['meanUiGap']} s, long gaps {rep['longGaps'] or 'none'}")


def check_style(ed, report: dict):
    n = len(ed.data.get("glitch", []))
    report["style"] = {"variant": ed.variant, "endCard": ed.end_card_mode, "endCardSeconds": round(ed.end_frames / ed.fps, 3),
                       "glitches": n, "hook": (ed.hook or {}).get("id")}
    w = qc.glitch_warning(n, (ed.data.get("review") or {}).get("glitchMax"))
    if w:
        report["warnings"].append(w)


def take_kinds(ed) -> dict[str, str]:
    """Take id -> kind of the source the take SHOWS (sources.<id>.kind, the picture source of a
    cutaway). Only screens are listed: every other take is a camera take."""
    return {k.id: "screen" for k in ed.takes if ed.is_screen(k)}


def screen_hint(ed, k, flags: list[str]) -> str | None:
    """Heuristic, never a classification: a take whose source has no declared kind and tonemap
    "off" (how screen captures and site plates are usually declared) and that clips blacks or
    whites may be a screen. The review only suggests declaring it; the take stays a camera take,
    because a dark camera shot with tonemap off is a real exposure problem."""
    src = ed.picture_source_of(k)
    if src is None or src.kind_declared or src.tonemap != "off":
        return None
    if not any(f.startswith(("pretos estourados", "brancos estourados")) for f in flags):
        return None
    return f"se a fonte {src.id} é tela ou site, declare \"kind\": \"screen\" em sources.{src.id}"


def check_color(ed, work: Path, video: Path, timing: dict, report: dict):
    base = work / "base.mp4"
    src, source = (base, "base.mp4") if base.exists() else (video, "entrega (com interface)")
    try:
        # screen takes (sources.<id>.kind "screen" or "site", adlib.SCREEN_KINDS) stay out of medians and flags
        c = qc.color_report(src, timing["takes"], ed.fps, source, take_kinds(ed))
    except RuntimeError as e:
        report["color"] = {"source": source, "takes": [], "error": str(e)[:300]}
        report["warnings"].append(f"cor por trecho não medida: {str(e)[:120]}")
        return
    if said := qc.match_takes(src, timing["takes"], ed.fps, c["takes"]):
        report["warnings"].append(said)
    report["color"] = c
    if c.get("cast"):
        report["warnings"].append(c["cast"])
    takes = {k.id: k for k in ed.takes}
    for t in c["takes"]:
        if t["flags"]:
            hint = screen_hint(ed, takes[t["id"]], t["flags"]) if t["id"] in takes else None
            report["warnings"].append(f"cor do trecho {t['id']}: {'; '.join(t['flags'])}" + (f" ({hint})" if hint else ""))
        if "match" in t:
            report["warnings"].append(f"cor do trecho {t['id']}: {qc.match_text(t['match'])}")
    media_tools.log("colour per take: " + ", ".join(f"{t['id']} Y{t['luma']:.0f} S{t['saturation']:.2f}" + (" tela" if t.get("kind") == "screen" else "")
                                           for t in c["takes"])
                    + (f"; white R-G {c['white']['rg']:+.1f} B-G {c['white']['bg']:+.1f}" if c.get("white") else ""))


def music_of_delivery(ed, work: Path, warnings: list | None = None) -> tuple[Path, dict, str]:
    """(music stem, mix settings, where they came from) of the delivery under review. `music.py
    apply` remixes into its own folder and writes the additive `music` (path relative to the work
    folder) and `mix` (the settings of that mix) into stems/stems.json; the voice/music gap must
    be measured on that track, not on the <work>/music.wav of the build. Without the field (a plain
    build, older workspaces) it is <work>/music.wav and the edit's `mix`, as before; a `music` that
    points at a missing file falls back to them with a warning."""
    doc = load_stems(work)
    rel = doc.get("music") if doc else None
    if isinstance(rel, str) and rel.strip():
        p = Path(rel)
        p = p if p.is_absolute() else work / p
        if p.is_file():
            stem_mix = doc.get("mix") if isinstance(doc.get("mix"), dict) else {}
            return p, {**mix_settings(ed.data), **stem_mix}, "stems/stems.json"
        if warnings is not None:
            warnings.append(f"stems/stems.json aponta a trilha {rel}, que não existe; voz × trilha medida em music.wav")
    return work / "music.wav", mix_settings(ed.data), "music.wav"


def check_audio_gap(ed, work: Path, rv: Path, report: dict):
    voice = work / "voice.wav"
    music, mix, music_from = music_of_delivery(ed, work, report["warnings"])
    a = report.setdefault("audio", {"lufs": report.get("lufs"), "truePeak": report.get("truePeak")})
    if not (voice.exists() and music.exists()):
        a["voiceMusic"] = {"music": None, "reason": f"voice.wav/{music.name} ausentes"}
        return
    vb, mb = qc.render_buses(voice, music, bus_filter(mix, wav_samples(voice)), rv / "buses")
    target = float((ed.data.get("review") or {}).get("musicUnderVoiceDb", qc.GAP_MIN))
    gap = qc.voice_music_gap(qc.momentary(vb), qc.momentary(mb), target)
    gap["musicDb"] = mix["musicDb"]
    if music_from != "music.wav":
        gap["musicFile"] = str(music)         # additive: only when stems.json names the remix's track
    a["voiceMusic"] = gap
    if gap.get("medianDb") is not None and gap["medianDb"] < target:
        report["warnings"].append(f"trilha {gap['medianDb']:.1f} dB sob a voz (mediana enquanto a voz fala; alvo >= {target:.0f} dB): "
                                  f"baixe mix.musicDb (hoje {mix['musicDb']}) em ~{target + 1 - gap['medianDb']:.0f} dB")
    media_tools.log(f"voice/music gap: {gap}")


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("edit", help="edit.json of the video")
    ap.add_argument("--work", required=True, help="work folder of the build; the results go to its review/ folder")
    ap.add_argument("--video", help="MP4 to review (default: the delivery of this version)")
    ap.add_argument("--reference", help="reference MP4 for review/compare.png; needs --compare")
    ap.add_argument("--compare", default="", help="pairs REF_T:OUR_T separated by commas")
    ap.add_argument("--no-transcribe", action="store_true", help="skip the Whisper voice check (tests, quick passes)")
    ap.add_argument("--summary", action="store_true", help="print only the compact QC table; full log in review/review.log")
    ap.add_argument("--destinations", help="safe zones to check, e.g. reels,tiktok (default: the edit's destinations)")
    ap.add_argument("--hook", help="review a hook version (edit.json hooks[]); its folder is WORK/hooks/<id>")
    ap.add_argument("--strict-caption-face", action="store_true",
                    help="exit with an error when the caption covers the head or the neck in a take without "
                         "takes[].caption.faceChecked (default: a warning)")
    args = ap.parse_args()
    ed = adlib.load_edit(args.edit, hook=args.hook)
    work = Path(args.work).resolve()
    if ed.hook:
        work = work / "hooks" / ed.hook["id"]
    rv = work / "review"; rv.mkdir(parents=True, exist_ok=True)
    if not args.summary:
        report = run_review(ed, work, rv, args)
    else:
        with open(rv / "review.log", "w", encoding="utf-8") as logf, contextlib.redirect_stdout(logf):
            report = run_review(ed, work, rv, args)
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")    # Windows consoles default to cp1252
        print(qc.format_summary(report))
        print(f"(log completo: {rv / 'review.log'}; dados: {rv / 'review.json'})")
    strict_exit(report)
    return report


def strict_exit(report: dict) -> None:
    """--strict-caption-face: exit 1 when the caption × face check failed (capface.strict_failures)."""
    fails = ((report.get("captionFace") or {}).get("strict") or {}).get("failures")
    if fails:
        raise SystemExit("legenda × rosto (--strict-caption-face) reprovada:\n- " + "\n- ".join(fails))


STEMS_SCHEMA = "clipforge.vertical-ad-stems"


def load_stems(work: Path) -> dict | None:
    """<work>/stems/stems.json when it is a clipforge.vertical-ad-stems v1 object, else None."""
    try:
        doc = json.loads((work / "stems" / "stems.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    ok = isinstance(doc, dict) and doc.get("schema") == STEMS_SCHEMA and doc.get("version") == 1
    return doc if ok else None


def delivered_video(ed, work: Path) -> tuple[Path, str]:
    """(MP4 to review, where it came from). The compose stage writes <work>/stems/stems.json
    (clipforge.vertical-ad-stems v1) only after the delivery is in place, with its absolute path:
    that is the last MP4 the build wrote for this folder, --output included. Shiva Switch parte 2
    (09/12): `build.py --output 002 ...` and the summary still said «QC 001 - ...», because the
    review read edit.json `output`. Without a usable receipt (older workspaces, a missing file) the
    edit's `output` is used, as before."""
    doc = load_stems(work)
    if doc and isinstance(doc.get("output"), str) and doc["output"]:
        out = Path(doc["output"])
        if out.is_file():
            return out.resolve(), "stems/stems.json"
    return delivered_path(ed).resolve(), "edit.json output"


def run_review(ed, work: Path, rv: Path, args) -> dict:
    dests = zones.parse_destinations(args.destinations) or zones.destinations_of(ed)
    if args.video:
        video, video_from = Path(args.video).resolve(), "--video"
    else:
        video, video_from = delivered_video(ed, work)
    media_tools.log(f"reviewing {video} (from {video_from})")
    timing = load_timing(ed, work)
    # decisions are validated first: a malformed file stops the run before minutes of decoding
    dec_path = rv / "listen-decisions.json"
    decisions = validate_decisions(json.loads(dec_path.read_text(encoding="utf-8"))) if dec_path.exists() else []
    problems, items = [], []
    report = {"video": str(video), "videoFrom": video_from, "warnings": []}

    info = media_tools.ffprobe_json(str(video))
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    frames = media_tools.probe_count(media_tools.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(video)]).stdout)
    media_tools.log(f"video {v['width']}x{v['height']} {v.get('r_frame_rate')} frames={frames} (expected {ed.total_frames}) primaries={v.get('color_primaries')}")
    if (v["width"], v["height"]) != (1080, 1920):
        problems.append("output is not 1080x1920")
    if frames != ed.total_frames:
        problems.append("frame count differs from edit.json")
    if v.get("color_primaries") != "bt709":
        problems.append("missing BT.709 tag")
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(video), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    lufs = float(re.findall(r"I:\s+(-?\d+(?:\.\d+)?) LUFS", r.stderr)[-1]); peak = float(re.findall(r"Peak:\s+(-?\d+(?:\.\d+)?) dBFS", r.stderr)[-1])
    media_tools.log(f"loudness {lufs} LUFS, true peak {peak} dBFS (target {ed.data.get('mix', {}).get('lufs', -14)} / <= -1)")
    if abs(lufs - ed.data.get("mix", {}).get("lufs", -14)) > 1.0 or peak > -0.8:
        problems.append("loudness/peak outside target")
    report.update({"frames": frames, "lufs": lufs, "truePeak": peak})

    n = int(ed.total * 2)
    rows = (n + 7) // 8
    media_tools.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf", f"fps=2,{zones.mask_filter(dests)},scale=240:-1,tile=8x{rows}", "-frames:v", "1", str(rv / "sheet.png")])
    sel = "+".join(f"between(n\\,{int(round(k.out_end * ed.fps)) - 8}\\,{int(round(k.out_end * ed.fps)) + 7})" for k in ed.takes)
    media_tools.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf", f"select='{sel}',scale=150:-1,tile=16x{len(ed.takes)}", "-fps_mode", "vfr", "-frames:v", "1", str(rv / "cuts.png")])
    if args.reference and args.compare:
        ins, filt, lay = [], [], []
        pairs = [p.split(":") for p in args.compare.split(",")]
        for i, (rt, ot) in enumerate(pairs):
            ins += ["-ss", rt, "-i", args.reference, "-ss", ot, "-i", str(video)]
            filt += [f"[{2 * i}]scale=300:-1[r{i}]", f"[{2 * i + 1}]scale=300:-1[o{i}]"]
            lay += [f"[r{i}]", f"[o{i}]"]
        xs = "|".join(f"{300 * j}_0" for j in range(len(lay)))
        media_tools.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(filt) + ";" + "".join(lay) + f"xstack=inputs={len(lay)}:layout={xs}",
                         "-frames:v", "1", str(rv / "compare.png")])

    ov_dir = work / "ov"
    ov_small = decode_overlay(ov_dir, ed.fps, ed.total_frames) if (ov_dir / "o_0000.png").exists() else None
    check_composition(ed, work, video, timing, problems, report, ov_small)
    check_cover(ed, work, video, items, report, ov_small)
    check_cut_edges(ed, rv, items, report)
    rects = load_rects(ed, work, rv, report)
    check_safe_zones(ed, rects, dests, report)
    if rects is not None:
        # same suggestion lines as preview.py (capfit.js measures only when a caption overflows)
        advice = safearea.caption_advice(ed, work, dests, report["safeZones"]["violations"])
        report["safeZones"]["captionFit"] = advice
        report["warnings"] += advice
    import capstyle                        # groups over captions.maxWords, same lines as preview.py
    report["captionGroups"], group_lines = capstyle.max_words_report(ed, work)
    report["warnings"] += group_lines
    check_caption_face(ed, work, rects, dests, report, problems, getattr(args, "strict_caption_face", False))
    check_caption_contrast(ed, work, rects, dests, report)
    check_page_text(ed, rects, report)
    check_rhythm(ed, work, timing, rects, report)
    check_style(ed, report)
    check_color(ed, work, video, timing, report)
    check_audio_gap(ed, work, rv, report)
    if args.no_transcribe:
        report["voiceSimilarity"] = None
        report["warnings"].append("voice not re-transcribed (--no-transcribe)")
    else:
        check_voice(ed, work, rv, problems, items, report)
        speech.words_came_ready()

    items = apply_decisions(assign_ids(items), decisions, {k.id: k.text for k in ed.takes})
    queue = {"schema": QUEUE_SCHEMA, "version": 1, "edit": str(ed.path), "video": str(video),
             "createdAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
             "items": [{"id": it["id"], "kind": it["kind"], "take": it["take"], "start": it["start"], "end": it["end"],
                        "expected": it["expected"], "heard": it["heard"], "note": it["note"], "resolved": it["resolved"]} for it in items]}
    write_json_atomic(rv / "listen.json", queue)
    report["problems"] = problems
    report["listening"] = {"path": str(rv / "listen.json"), "total": len(items), "pending": sum(not it["resolved"] for it in items)}
    report["sheets"] = [str(rv / f) for f in ("sheet.png", "cuts.png", "compare.png", "caption-face.png") if (rv / f).exists()]
    write_json_atomic(rv / "review.json", report)
    for it in queue["items"]:
        media_tools.log(f"listen {it['id']:<16} {it['start']:6.2f}-{it['end']:6.2f} {'ok ' if it['resolved'] else '...'} "
                        f"{it['expected']!s} -> {it['heard']!s}")
    for w in report["warnings"]:
        media_tools.log(f"warning: {w}")
    media_tools.log("\n" + ("OK: no automatic problems. Now LOOK at the sheets (gaze, overlap, safe zones) and LISTEN to review/listen.json before delivering." if not problems else
                            "PROBLEMS:\n- " + "\n- ".join(problems)))
    media_tools.log("sheets: " + ", ".join(report["sheets"]))
    return report


if __name__ == "__main__":
    main()
