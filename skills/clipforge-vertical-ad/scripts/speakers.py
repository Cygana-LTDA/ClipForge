"""Map who speaks where in a raw take: presenter (lavalier, loud) vs off-camera voices (dictation).

Lotus recordings include the director dictating each line before the presenter repeats it. Only the
presenter may appear in the edit. This script transcribes the take WITHOUT VAD, measures the level
of every word and labels it with a two-cluster threshold guarded by a floor (see
``speaker_threshold``). With ``--gaze`` it also writes one face-centred strip per phrase and a
mouth-motion value per word (a still mouth while a voice speaks points to an off-camera voice).
Treat the labels as evidence to confirm with takes.py and the strips, not as a final decision.

``--by pitch`` (2026-12-07, Pixel «O chamado»: the client is a phone voice at almost the T.I.'s
level, so the level split cannot tell them apart) labels by voice pitch instead: the median F0 of
each word (ingest.median_f0, the same measure ingest.py writes per word) and the two-means on log-F0
of ingest.pitch_groups, which only splits when the group medians are >= 1.35x apart AND the labels
are coherent in time (2026-12-09, IRISAC «O desconto das duas»: one man's intonation split 1.68x
apart, the labels flipping word by word inside his sentences). More than ``--pitch-max-flips`` (4 %)
of the voiced words flipping alone inside a phrase is one voice; under it, such a word takes its
neighbours' voice (``relabelled: "pitch"``). The presenter is the louder group (the lavalier is on
the presenter) unless ``--presenter low|high`` says which; unvoiced words take the label of the
nearest voiced word. The default stays ``--by level``.

Output: ``<work>/speakers.json`` in the ``clipforge.speaker-map`` v1 contract (schema, version,
floorDb, split, face, words[].speaker/gaze, phrases[].gazeStrip). Extra fields (``window``,
``clusters``, ``words[].mouthMotion``...) are additive evidence and do not change the contract.

usage: .venv/Scripts/python.exe skills/clipforge-vertical-ad/scripts/speakers.py SOURCE --work DIR
       [--by level|pitch] [--presenter loud|low|high] [--pitch-min-sep 1.35] [--pitch-max-flips 0.04]
       [--floor -30] [--min-sep 6] [--threshold -27] [--start S --end E]
       [--face x,y | --edit edit.json [--take R1]] [--gaze] [--hotwords "IRISAC fila recado"]
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

import numpy as np

import adlib
import face as facelib
import ingest

SCHEMA = "clipforge.speaker-map"
VERSION = 1
# Lavalier presenter words sit around -17..-28 dB and the off-camera dictation around -32..-48 dB
# in the Lote 30-11 and IRISAC raws. A quiet group whose centre is still above -30 dB is the
# presenter's own softer words, not a second voice (Pixel IMG_0016 was split in half without this).
# Validation 2026-12-01 (low/high centres): Pixel 3.5-8.6 s -24.6/-20.6 (one voice), Cygana 8-42 s
# -40.5/-22.7, Shiva 86-98 s -37.4/-24.1, AtomX 200-218 s -33.7/-24.9. AtomX is the close call: a
# wide shot where the presenter's soft words reach -31..-34 dB, so a lower floor would miss it.
DEFAULT_FLOOR = -30.0
# Centres of two voices were 8.8-17.9 dB apart in those raws (IRISAC ~12 from its notes); one
# voice's loud/soft words split by k-means sit closer (Pixel: 4.0 dB per region, 5.7 dB in one
# pass), so below this the take is treated as one voice even when the low centre is under the floor.
DEFAULT_MIN_SEP = 6.0
PHRASE_GAP = 0.8            # seconds of gap that end a phrase even when the label is the same
MOTION_FPS = 15.0
REGION_PAD = 0.15           # silence kept around each energy region when it is transcribed alone
MIN_LEVEL_SPAN = 0.1        # shortest span (s) a word level is measured over
ISLAND_GAP = 0.15           # smooth_islands: "no pause" between words
ISLAND_MARGIN = 6.0         # smooth_islands: at most this many dB under the threshold
# Mouth motion relative to the window's quiet level (face.relative_motion), per phrase. Validation
# (2026-12-01, _regressao/speakers-*): presenter phrases 3.5-6.3 (Cygana 8-42 s, Shiva 86-98 s),
# dictation phrases 0.4-1.6, one dictated "Calma," 2.4 right before the presenter spoke (the 1/3 s
# smoothing leaks her next line into it). In a short one-voice window the baseline is speech
# itself (Pixel 3.5-8.6 s: 1.6). In the AtomX wide shot the face is ~130 px and the measure follows
# the face position: presenter take D read 4.6-5.1 with one automatic face and 1.3 with another
# 30 px away; there he also moves his lips along with the dictation. These only print "?" hints in
# the log; labels come from levels.
MOUTH_STILL = 1.3
MOUTH_MOVING = 2.0
PITCH_MIN_SPAN = 0.08       # shortest span (s) a word's pitch is measured over (as ingest.measure_words)


def _runs(mask: np.ndarray) -> list[list]:
    """[value, start, end) runs of a 1-D boolean array."""
    runs = []
    for i, v in enumerate(mask.tolist()):
        if runs and runs[-1][0] == v:
            runs[-1][2] = i + 1
        else:
            runs.append([v, i, i + 1])
    return runs


def split_by_level(env: np.ndarray, regions: list[dict], level: float, step: float = 0.1,
                   gap: float = 0.4, min_run: float = 0.8) -> list[dict]:
    """Split each energy region where the voice changes level for at least ``min_run`` seconds.

    Whisper also drops a quiet voice that follows a loud one inside the same clip: in Shiva
    IMG_0038 the region 88.9-94.1 s holds the presenter (-20 dB) and then the dictation (-36 dB,
    91.45-93.9 s), and only the presenter came out. Loud (> ``level``) and quiet stretches are
    transcribed apart. Dips shorter than ``gap`` inside loud speech (between syllables) do not
    split, and stretches shorter than ``min_run`` join their neighbour (a dictated line lasts 1.5 s
    or more; a soft word of the presenter alone, 0.5 s in Pixel IMG_0016, must not become a clip
    of its own, because Whisper mis-hears isolated half-second clips). ``env`` is the
    ``step``-second dB envelope of the same audio as ``regions``."""
    out = []
    g, mr = max(1, int(round(gap / step))), max(1, int(round(min_run / step)))
    for r in regions:
        i0, i1 = int(round(r["start"] / step)), int(round(r["end"] / step))
        seg = env[i0:i1]
        if not len(seg):
            continue
        loud = seg > level
        for v, a, b in _runs(loud):
            if not v and b - a < g and a > 0 and b < len(loud):
                loud[a:b] = True
        runs = _runs(loud)
        merged: list[list] = []
        for run in runs:
            if merged and run[2] - run[1] < mr:
                merged[-1][2] = run[2]          # too short: belongs to the previous stretch
            elif merged and merged[-1][2] - merged[-1][1] < mr:
                merged[-1] = [run[0], merged[-1][1], run[2]]   # previous was too short: absorb it
            else:
                merged.append(list(run))
        # adjacent stretches with the same level after merging become one
        final: list[list] = []
        for run in merged:
            if final and final[-1][0] == run[0]:
                final[-1][2] = run[2]
            else:
                final.append(run)
        for v, a, b in final:
            out.append({"start": round((i0 + a) * step, 2), "end": round((i0 + b) * step, 2), "loud": bool(v)})
    return out


def transcribe_by_region(a: np.ndarray, sr: int, regions: list[dict], hotwords: str, language: str,
                         pad: float = REGION_PAD, offset: float = 0.0) -> list[dict]:
    """Transcribe each energy region on its own (times relative to ``a``).

    One Whisper pass over a take where the presenter REPEATS the dictated line collapses the two
    readings into one: in Shiva IMG_0038 86-98 s the dictation (91.45-93.9 s) came out as a single
    word "manda" stretched over 91.5-95.6 s, and in Cygana the presenter's whole line became the
    last word ("regra?", 3 s long). Dictation and repetition are separated by a pause, so isolating
    the regions keeps both readings with tight word times (and honest per-word levels). It costs one
    encoder pass per region; ``--whole-pass`` keeps the old single pass.

    One flushed ``região i/n`` line per region (``offset`` only shifts the printed times to the raw
    file): with stdout redirected to a file a long take otherwise showed nothing for ~10 min."""
    total = len(a) / sr
    words: list[dict] = []
    n = len(regions)
    for i, r in enumerate(regions):
        # pad into the silence around the region, never past the middle of the gap to a neighbour
        lo = r["start"] - pad if i == 0 else max(r["start"] - pad, (regions[i - 1]["end"] + r["start"]) / 2)
        hi = r["end"] + pad if i == len(regions) - 1 else min(r["end"] + pad, (r["end"] + regions[i + 1]["start"]) / 2)
        lo, hi = max(0.0, lo), min(total, hi)
        span = f"{lo + offset:.2f}-{hi + offset:.2f} s"
        if hi - lo < 0.2:
            adlib.log(f"região {i + 1}/{n} {span}: curta demais, ignorada")
            continue
        t = time.monotonic()
        got = adlib.transcribe(a[int(lo * sr):int(hi * sr)], hotwords, language)
        for w in got:
            s, e = lo + w["start"], min(hi, lo + w["end"])
            words.append({**w, "start": s, "end": max(s, e)})
        adlib.log(f"região {i + 1}/{n} {span}: {len(got)} palavra{'' if len(got) == 1 else 's'} "
                  f"em {time.monotonic() - t:.1f} s")
    return words


def measure_levels(words: list[dict], a: np.ndarray, sr: int, offset: float = 0.0, min_span: float = MIN_LEVEL_SPAN) -> None:
    """RMS dB of each word (as adlib.word_levels), but over at least ``min_span`` seconds centred
    on the word: Whisper emits zero-length words (Cygana "pessoa" 36.28-36.28), which measured
    -99 dB and became "off-camera" whatever their real level."""
    for w in words:
        s, e = w["start"] - offset, w["end"] - offset
        if e - s < min_span:
            mid = (s + e) / 2
            s, e = mid - min_span / 2, mid + min_span / 2
        w["db"] = round(adlib.db(a[max(0, int(s * sr)):max(0, int(e * sr))]), 1)


def two_centres(values: list[float]) -> tuple[float, float] | None:
    """1-D two-means on word levels: (low centre, high centre). None without values."""
    v = np.array([x for x in values if x > -90], dtype=float)
    if not len(v):
        return None
    lo, hi = float(np.percentile(v, 20)), float(np.percentile(v, 80))
    for _ in range(50):
        m = (lo + hi) / 2
        a, b = v[v < m], v[v >= m]
        if not len(a) or not len(b):
            break
        nlo, nhi = float(a.mean()), float(b.mean())
        if nlo == lo and nhi == hi:
            break
        lo, hi = nlo, nhi
    return lo, hi


def speaker_threshold(values: list[float], floor: float = DEFAULT_FLOOR, min_sep: float = DEFAULT_MIN_SEP) -> dict:
    """Decide whether the take has two voices and where the cut between them is.

    Returns ``{threshold, split, low, high, separationDb, reason}``. The midpoint of two k-means
    centres always "finds" two groups, even in a take with one voice, so it is only trusted when:
    - the low centre is BELOW ``floor`` (a far voice; a soft lavalier word stays above it), and
    - the centres are at least ``min_sep`` dB apart.
    Otherwise ``split=false`` and every word is the presenter. One more guard: if even the high
    centre is below the floor, nothing in the take reached lavalier level; then ``split=true`` with
    the floor as threshold, so those quiet words are NOT promoted to presenter (a dictation-only
    window must never come out as presenter speech).
    """
    c = two_centres(values)
    if c is None:
        return {"threshold": round(floor, 1), "split": False, "low": None, "high": None, "separationDb": None,
                "reason": "no measurable words"}
    lo, hi = c
    sep = hi - lo
    base = {"low": round(lo, 1), "high": round(hi, 1), "separationDb": round(sep, 1)}
    if hi < floor:
        return {"threshold": round(floor, 1), "split": True, **base,
                "reason": f"every group below the floor ({hi:.1f} < {floor:.1f} dB): no lavalier voice, all off-camera"}
    mid = (lo + hi) / 2
    if lo >= floor:
        return {"threshold": round(mid, 1), "split": False, **base,
                "reason": f"low group {lo:.1f} dB is above the floor {floor:.1f} dB: one voice"}
    if sep < min_sep:
        return {"threshold": round(mid, 1), "split": False, **base,
                "reason": f"groups only {sep:.1f} dB apart (< {min_sep:.1f}): one voice"}
    return {"threshold": round(mid, 1), "split": True, **base,
            "reason": f"two voices: {hi:.1f} vs {lo:.1f} dB"}


def label_words(words: list[dict], threshold: float, split: bool) -> None:
    for w in words:
        w["speaker"] = "offscreen" if split and w["db"] < threshold else "presenter"
        # No gaze detector exists here: a strip is for a human to look at, not a measurement.
        w["gaze"] = "unknown"


def measure_pitch(words: list[dict], a: np.ndarray, sr: int, offset: float = 0.0, min_span: float = PITCH_MIN_SPAN) -> None:
    """Median F0 (Hz, rounded) of each word, None when unvoiced: ingest.median_f0 over the word,
    at least ``min_span`` seconds long."""
    for w in words:
        s, e = w["start"] - offset, max(w["end"], w["start"] + min_span) - offset
        seg = a[max(0, int(s * sr)):max(0, int(e * sr))]
        f = ingest.median_f0(seg, sr) if len(seg) else None
        w["f0"] = round(f) if f else None


def label_by_pitch(words: list[dict], groups: dict, presenter: str = "loud") -> str | None:
    """Label words from ingest.pitch_groups. Without a split every word is the presenter (as
    label_words). With one, the presenter is the ``presenter`` group: "low" or "high" pitch, or
    "loud" = the group with the higher median word level. Unvoiced words (f0 None) take the group
    of the nearest voiced word in time. Returns the presenter's group ("low"/"high") or None."""
    if not groups.get("split"):
        label_words(words, 0.0, False)
        return None
    thr = groups["threshold"]
    voiced = [w for w in words if w.get("f0")]
    side = {id(w): "high" if w["f0"] >= thr else "low" for w in voiced}
    # one voice per phrase: a word flipped alone between two words of the other side follows them
    for w in ingest.flip_words(ingest.voiced_phrases(words), thr):
        side[id(w)] = "low" if side[id(w)] == "high" else "high"
        w["relabelled"] = "pitch"
    for w in words:
        if id(w) not in side:
            mid = (w["start"] + w["end"]) / 2
            side[id(w)] = side[id(min(voiced, key=lambda v: abs((v["start"] + v["end"]) / 2 - mid)))]
    if presenter == "loud":
        med = {g: np.median([w["db"] for w in voiced if side[id(w)] == g]) for g in ("low", "high")}
        presenter = "high" if med["high"] >= med["low"] else "low"
    for w in words:
        w["speaker"] = "presenter" if side[id(w)] == presenter else "offscreen"
        w["gaze"] = "unknown"
    return presenter


def smooth_islands(words: list[dict], threshold: float, max_gap: float = ISLAND_GAP, max_words: int = 2,
                   max_dur: float = 0.8, margin: float = ISLAND_MARGIN) -> list[dict]:
    """Give back to the presenter a short "off-camera" island inside continuous presenter speech.

    Dictation and repetition alternate with a pause; nobody dictates one word in the middle of the
    presenter's sentence. In AtomX IMG_0013 212.45-216.7 s (approved take D) the presenter's soft
    "o" (-30.7 dB) and "visita" (-29.4 dB) fell just under the -29.3 dB threshold with no gap to
    the presenter words around them. An island is relabelled only when it has at most
    ``max_words`` words / ``max_dur`` s, touches presenter words on BOTH sides (gaps <= ``max_gap``)
    and every word is within ``margin`` dB under the threshold; a run at the end of a phrase is
    never touched (that is where dictation starts right after the presenter: Cygana R4). Returns
    the relabelled words, marked ``relabelled: "island"``."""
    changed = []
    i, n = 0, len(words)
    while i < n:
        if words[i]["speaker"] != "offscreen":
            i += 1
            continue
        j = i
        while j < n and words[j]["speaker"] == "offscreen":
            j += 1
        run = words[i:j]
        ok = (0 < i and j < n and len(run) <= max_words and run[-1]["end"] - run[0]["start"] <= max_dur
              and run[0]["start"] - words[i - 1]["end"] <= max_gap and words[j]["start"] - run[-1]["end"] <= max_gap
              and all(w["db"] >= threshold - margin for w in run))
        if ok:
            for w in run:
                w["speaker"] = "presenter"
                w["relabelled"] = "island"
                changed.append(w)
        i = j
    return changed


def group_phrases(words: list[dict], gap: float = PHRASE_GAP) -> list[dict]:
    """Consecutive words with the same speaker and gaps < ``gap`` seconds."""
    phrases = []
    for w in words:
        if phrases and phrases[-1]["speaker"] == w["speaker"] and w["start"] - phrases[-1]["end"] < gap:
            p = phrases[-1]
            p["end"] = w["end"]
            p["text"] += " " + w["text"]
            p["_w"].append(w)
        else:
            phrases.append({"speaker": w["speaker"], "start": w["start"], "end": w["end"], "text": w["text"], "_w": [w]})
    for p in phrases:
        ws = p.pop("_w")
        dbs = [x["db"] for x in ws if x["db"] > -90] or [x["db"] for x in ws]   # -99 = nothing measured
        p["db"] = round(sum(dbs) / len(dbs), 1)
        mm = [x["mouthMotion"] for x in ws if x.get("mouthMotion") is not None]
        if mm:
            p["mouthMotion"] = round(sum(mm) / len(mm), 2)
        p["gazeStrip"] = None
    return phrases


def motion_check(phrases: list[dict], still: float = MOUTH_STILL, moving: float = MOUTH_MOVING) -> list[str]:
    """Human-readable doubts where the level label and the mouth disagree. Evidence only: the
    labels are never changed from the mouth motion."""
    notes = []
    for i, p in enumerate(phrases):
        m = p.get("mouthMotion")
        if m is None:
            continue
        if p["speaker"] == "presenter" and m < still:
            notes.append(f"phrase {i} ({p['start']:.2f}-{p['end']:.2f}) is loud but the mouth is still ({m:.2f}): check the strip")
        if p["speaker"] == "offscreen" and m >= moving:
            notes.append(f"phrase {i} ({p['start']:.2f}-{p['end']:.2f}) is quiet but the mouth moves ({m:.2f}): check the strip")
    return notes


def write_json_atomic(path: Path, obj) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("--work", required=True)
    ap.add_argument("--threshold", type=float, default=None,
                    help="force this dB threshold (split=true) instead of the automatic decision")
    ap.add_argument("--floor", type=float, default=DEFAULT_FLOOR,
                    help="the low group must be below this dB to count as a second voice")
    ap.add_argument("--min-sep", type=float, default=DEFAULT_MIN_SEP, help="minimum dB between group centres")
    ap.add_argument("--start", type=float, default=None, help="analyse only from here (seconds in SOURCE)")
    ap.add_argument("--end", type=float, default=None, help="analyse only up to here (seconds in SOURCE)")
    ap.add_argument("--face", default=None, help="x,y of the face in the decoded (rotated) raw frame")
    ap.add_argument("--edit", default=None, help="edit.json whose frame.face locates the face")
    ap.add_argument("--take", default=None,
                    help="with --edit: the take whose frame applies (default: the take of SOURCE overlapping the window most)")
    ap.add_argument("--no-auto-face", action="store_true", help="do not run the heuristic face detection")
    ap.add_argument("--gaze", action="store_true", help="face strips per phrase (gaze/p_NNNN.png) and mouth motion per word")
    ap.add_argument("--strip-frac", type=float, default=None, help="gaze strip side as a fraction of the frame height")
    ap.add_argument("--whole-pass", action="store_true",
                    help="one Whisper pass over the whole window (faster; merges repeated lines)")
    ap.add_argument("--hotwords", default="")
    ap.add_argument("--language", default="pt")
    ap.add_argument("--by", choices=["level", "pitch"], default="level",
                    help="split the voices by word level (default, lavalier vs dictation) or by pitch (two voices at a similar level)")
    ap.add_argument("--presenter", choices=["loud", "low", "high"], default="loud",
                    help="with --by pitch: which pitch group is the presenter (default: the louder one)")
    ap.add_argument("--pitch-min-sep", type=float, default=ingest.PITCH_MIN_SEP,
                    help="with --by pitch: minimum ratio between the group medians (default 1.35)")
    ap.add_argument("--pitch-max-flips", type=float, default=ingest.PITCH_MAX_FLIPS,
                    help="with --by pitch: largest share of voiced words that may flip alone inside a phrase (default 0.04)")
    args = ap.parse_args()
    if args.by == "pitch" and args.threshold is not None:
        ap.error("--threshold is a level (dB) cut: it does not apply to --by pitch")

    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    duration = float(adlib.ffprobe_json(args.source)["format"]["duration"])
    t0 = max(0.0, args.start or 0.0)
    t1 = min(duration, args.end) if args.end is not None else duration
    if t1 <= t0:
        raise SystemExit(f"--end must be after --start (got {t0}-{t1}, duration {duration:.2f})")
    windowed = t0 > 0 or t1 < duration
    # takes.py reuses <work>/source16k.wav as the WHOLE file: a window gets its own name
    wav_name = f"source16k_{t0:.2f}-{t1:.2f}.wav" if windowed else "source16k.wav"
    wav = adlib.extract_wav(args.source, work / wav_name, t0 if windowed else None, (t1 - t0) if windowed else None)
    a, sr = adlib.read_wav(wav)
    regions = adlib.speech_regions(a, sr)
    if args.whole_pass:
        adlib.log(f"transcribing {len(a) / sr:.1f} s in one pass without VAD (faster-whisper medium)...")
        words = adlib.transcribe(a, args.hotwords, args.language)
    else:
        units = split_by_level(adlib.envelope(a, sr, 0.1), regions, args.floor)
        adlib.log(f"transcribing {len(units)} stretches ({len(regions)} energy regions split at level changes) "
                  f"of {len(a) / sr:.1f} s one by one, without VAD (faster-whisper medium)...")
        words = transcribe_by_region(a, sr, units, args.hotwords, args.language, offset=t0)
    for w in words:
        w["start"] = round(w["start"] + t0, 3)
        w["end"] = round(w["end"] + t0, 3)
        w["p"] = round(w["p"], 3)
    measure_levels(words, a, sr, offset=t0)

    pitch = None
    if args.threshold is not None:
        cl = {"threshold": round(args.threshold, 1), "split": True, "reason": "threshold given with --threshold"}
    else:
        cl = speaker_threshold([w["db"] for w in words], args.floor, args.min_sep)
    if args.by == "pitch":
        # threshold/floorDb keep the level decision as evidence; split and the labels come from pitch
        measure_pitch(words, a, sr, offset=t0)
        pg = ingest.pitch_groups([w["f0"] for w in words], args.pitch_min_sep, ingest.voiced_phrases(words),
                                 args.pitch_max_flips)
        side = label_by_pitch(words, pg, args.presenter)
        pitch = {**pg, "presenter": side, "presenterRule": args.presenter, "minRatio": args.pitch_min_sep}
        relabelled = sum(1 for w in words if w.get("relabelled") == "pitch")
        if relabelled:
            pitch["smoothed"] = relabelled
        cl = {**cl, "split": bool(pg["split"]), "levelSplit": cl["split"], "reason": f"by pitch: {pg['reason']}"}
        islands = []
    else:
        label_words(words, cl["threshold"], cl["split"])
        islands = smooth_islands(words, cl["threshold"]) if cl["split"] else []

    fw, fh, hdr = facelib.probe_frame(args.source)
    face = facelib.resolve_face(args.source, args.face, args.edit, (t0, t1), auto=not args.no_auto_face,
                                measure_size=args.gaze, take=args.take)
    motion = None
    track: list[dict] = []
    if args.gaze and face.get("x") is not None:
        if face["method"] == "auto" and t1 - t0 > 2 * facelib.FACE_BLOCK:
            # a long take: the presenter shifts in the chair, one median position is not enough
            adlib.log(f"locating the face every ~{facelib.FACE_BLOCK:.0f} s...")
            track = facelib.auto_face_track(args.source, t0, t1)
        if not track:
            track = [{**face, "start": round(t0, 2), "end": round(t1, 2)}]
        adlib.log("measuring mouth motion...")
        parts = [facelib.mouth_motion(args.source, b["start"], b["end"], b, fh, MOTION_FPS) for b in track]
        motion = {"t": [v for m in parts for v in m["t"]], "signal": [v for m in parts for v in m["signal"]],
                  "baseline": float(np.median([m["baseline"] for m in parts]))}
        for w in words:
            v = facelib.span_mean(motion, w["start"], w["end"])
            w["mouthMotion"] = None if v is None else round(v, 2)
    phrases = group_phrases(words)
    if track:
        (work / "gaze").mkdir(exist_ok=True)
        for i, p in enumerate(phrases):
            fb = facelib.face_at(track, p["start"], p["end"])
            box = facelib.strip_box(fb["x"], fb["y"], fw, fh, args.strip_frac, fb.get("size"))
            rel = f"gaze/p_{i:04d}.png"
            facelib.write_strip(args.source, p["start"], p["end"], box, work / rel, hdr=hdr)
            p["gazeStrip"] = rel

    for r in regions:
        r["start"] = round(r["start"] + t0, 2)
        r["end"] = round(r["end"] + t0, 2)
    out = {"schema": SCHEMA, "version": VERSION, "source": args.source, "language": args.language,
           "threshold": cl["threshold"], "floorDb": round(args.floor, 1), "split": cl["split"],
           "face": face, "words": words, "phrases": phrases, "regions": regions,
           "clusters": {k: cl.get(k) for k in ("low", "high", "separationDb", "reason")},
           "minSeparationDb": round(args.min_sep, 1)}
    if windowed:
        out["window"] = {"start": round(t0, 3), "end": round(t1, 3)}
    if pitch is not None:
        out["by"] = "pitch"           # additive: takes.py then does not use `threshold` as the voice cut
        out["pitch"] = pitch
        out["clusters"]["levelSplit"] = cl["levelSplit"]
    if len(track) > 1:
        out["faceTrack"] = track      # additive: per-block face used for strips and mouth motion
    if motion is not None:
        out["mouthMotion"] = {"fps": MOTION_FPS, "baselineLuma": round(motion["baseline"], 3),
                              "unit": "mean |frame diff| in the mouth box, smoothed 1/3 s, / the window's 25th percentile "
                                      "(1.0 = as still as usual)"}
    write_json_atomic(work / "speakers.json", out)

    if pitch is not None:
        adlib.log(f"\nby pitch: split={str(pitch['split']).lower()}, low ~{pitch['low']} Hz, high ~{pitch['high']} Hz, "
                  f"cut {pitch['threshold']} Hz, presenter = {pitch['presenter'] or 'everyone'} ({args.presenter}): {pitch['reason']}")
        if pitch.get("alternating") and pitch["split"]:
            adlib.log(f"! {pitch['flips']} word(s) flipped alone inside a phrase took their neighbours' voice "
                      "(relabelled: pitch); check the strips if both voices are real")
        elif pitch.get("alternating"):
            adlib.log(f"! the pitch labels alternated word by word ({pitch['flips']} words, {pitch['flipShare']:.0%}): one voice")
    else:
        adlib.log(f"\nthreshold {cl['threshold']:.1f} dB, floor {args.floor:.1f} dB, split={str(cl['split']).lower()}: {cl['reason']}")
    fdesc = "none" if face.get("x") is None else f"{face['x']:.0f},{face['y']:.0f} ({face['method']})"
    adlib.log(f"face: {fdesc}" + (f", confidence {face['confidence']}" if "confidence" in face else ""))
    if islands:
        adlib.log("relabelled presenter (soft words inside continuous presenter speech): "
                  + ", ".join(f"{w['text']} {w['start']:.2f} ({w['db']:.1f} dB)" for w in islands))
    adlib.log("P = presenter, d = off-camera" + ("; m = mouth motion" if motion else "") + "\n")
    for p in phrases:
        tag = "P" if p["speaker"] == "presenter" else "d"
        mm = f"  m{p['mouthMotion']:5.2f}" if p.get("mouthMotion") is not None else ""
        hz = ""
        if pitch is not None:
            f0 = [w["f0"] for w in words if w.get("f0") and p["start"] <= w["start"] and w["end"] <= p["end"]]
            hz = f"  {round(float(np.median(f0))) if f0 else '-':>4} Hz"
        adlib.log(f"{tag} {p['start']:7.2f}-{p['end']:7.2f}  {p['db']:6.1f} dB{hz}{mm}  {p['text']}")
    if motion is not None:
        for note in motion_check(phrases):
            adlib.log("   ? " + note)
    adlib.log("\nenergy regions (p85 dB): " + "  ".join(f"{r['start']}-{r['end']}({r['p85']})" for r in regions))
    adlib.log(f"\nwrote {work / 'speakers.json'}. Confirm candidate ranges with takes.py (words, edges, gaze).")


if __name__ == "__main__":
    main()
