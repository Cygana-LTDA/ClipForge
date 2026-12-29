"""Inspect candidate presenter takes before writing them into edit.json.

For each START:END range (seconds in the raw file, give ~0.5 s of slack around the speech) it:
- transcribes the isolated range without VAD (word timings are more precise than a whole-file pass),
  with LEAD_CONTEXT s of the real audio before it: Whisper glues the first word to the start of what
  it hears, so the words of the context are dropped and the first one of the range starts at the
  energy onset (range_words). Without this the first word was measured over silence and came out as
  a false "possible off-camera voice";
- measures each word's level and flags words below the presenter threshold (off-camera voice);
- finds the real speech onset/offset from the energy envelope and suggests cut points with
  silence margins, warning when the margin would include another voice;
- writes a gaze strip (4 fps crops CENTRED ON THE FACE, 10 per row) so you can confirm the
  presenter looks at the camera, and measures mouth motion per word when the face is known.

Face (see face.py): ``--face x,y`` > ``--edit edit.json`` (frame.face) > the face in
``<work>/speakers.json`` for the same source > automatic detection (OpenCV's Haar cascade when the
optional opencv-python-headless is in the .venv, else the skin heuristic, which centred the IRISAC
09/12 strips on a tattooed forearm) > the legacy fixed crop. Each range logs where its strip is
centred and which detector found it.
Threshold: ``--threshold`` > ``<work>/speakers.json`` for the same source (v1, or a legacy v0 map
re-decided from its word levels by legacy_map; its threshold when
split, else its floor: a one-voice take only flags words below the floor) > -27 dB.

usage: .venv/Scripts/python.exe verticalad/scripts/material/takes.py SOURCE --work DIR
       59.5:64.5 82.3:86.2 [--threshold -27] [--hotwords "IRISAC"] [--face x,y | --edit edit.json [--take R1]]
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import audio
import speech
import face as edit_face
from media import face as facelib
from media import media_tools
from speakers import DEFAULT_FLOOR, measure_levels, speaker_threshold

MOTION_CONTEXT = 3.0
LEAD_CONTEXT = 0.5          # seconds of real audio transcribed before the range (range_words)
ONSET_THR = -38.0           # dB of the speech edges (audio.speech_edges), as the suggested cut points

LEGACY_THRESHOLD = -27.0
# Pre-face-detection crop, kept only for when no face position is available at all.
LEGACY_STRIP = "fps=4,crop=iw*0.5:ih*0.2:iw*0.25:ih*0.3,scale=128:-1,tile={n}x1"


def parse_range(rng: str) -> tuple[float, float]:
    try:
        t0, t1 = (float(x) for x in rng.split(":"))
    except ValueError:
        raise SystemExit(f"range must be START:END in seconds (got {rng!r})")
    if t1 <= t0 or t0 < 0:
        raise SystemExit(f"range {rng!r}: END must be after START and START >= 0")
    return t0, t1


def speaker_map(work: Path, source: str) -> dict | None:
    """The speakers.json of this work dir when it is a map of the same source (v1, or a legacy
    v0 map re-decided by legacy_map), else None."""
    p = work / "speakers.json"
    if not p.exists():
        return None
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if "schema" not in d:
        d = legacy_map(d)
        if d is None:
            return None
    elif d.get("schema") != "clipforge.speaker-map" or d.get("version") != 1:
        return None
    try:
        same = Path(d["source"]).resolve() == Path(source).resolve()
    except (KeyError, TypeError, OSError):
        same = False
    return d if same else None


def legacy_map(d: dict) -> dict | None:
    """A legacy speakers.json (v0: no schema, lote 30/11) in the v1 shape takes.py reads, or None.

    The contract reads v0 maps (docs/index.html, clipforge.speaker-map). Their own `threshold` is
    NOT trusted: v0 always split the take in two k-means groups, which cut one voice in half
    (Pixel IMG_0016). The split is re-decided from the word levels the map stored, with the same
    rule as speakers.py v1 (speaker_threshold: low group below the floor and >= min_sep dB away);
    a map without measurable words gives None (default threshold). Face fields stay absent."""
    if not isinstance(d.get("source"), str):
        return None
    levels = [float(w["db"]) for w in d.get("words") or []
              if isinstance(w, dict) and isinstance(w.get("db"), (int, float)) and w["db"] > -90]
    if len(levels) < 2:
        return None
    dec = speaker_threshold(levels)
    return {"source": d["source"], "schema": "clipforge.speaker-map", "version": 0, "legacy": True,
            "threshold": dec["threshold"], "split": dec["split"], "floorDb": DEFAULT_FLOOR,
            "legacyThreshold": d.get("threshold"), "reason": dec["reason"]}


def pick_threshold(arg: float | None, smap: dict | None) -> tuple[float, str]:
    if arg is not None:
        return arg, "--threshold"
    if smap and smap.get("by") == "pitch" and isinstance(smap.get("floorDb"), (int, float)):
        # speakers.py --by pitch: the voices were told apart by pitch, so its level threshold is
        # not the cut between them; only the floor still marks a far, quiet voice
        return float(smap["floorDb"]), "speakers.json por tom (piso de nível)"
    if smap and isinstance(smap.get("threshold"), (int, float)) and isinstance(smap.get("split"), bool):
        name = "speakers.json legado (re-decidido)" if smap.get("legacy") else "speakers.json"
        if smap["split"]:
            return float(smap["threshold"]), f"{name} (two voices)"
        if isinstance(smap.get("floorDb"), (int, float)):
            return float(smap["floorDb"]), f"{name} floor (one voice)"
    return LEGACY_THRESHOLD, "default"


def pick_face(args, smap: dict | None, window: tuple[float, float]) -> dict:
    """The face for the whole run when one is given (--face / --edit, with the size measured
    once), else ``{"method": "per-range"}``: each range then gets its own (range_face)."""
    if args.face or args.edit:
        return edit_face.resolve_face(args.source, args.face, args.edit, window, measure_size=True, take=args.take)
    return {"x": None, "y": None, "method": "per-range"}


def _valid(f) -> bool:
    return isinstance(f, dict) and isinstance(f.get("x"), (int, float)) and isinstance(f.get("y"), (int, float))


def range_face(args, fc: dict, smap: dict | None, t0: float, t1: float, auto=None) -> dict:
    """Face for one range. --face: as given. --edit: the take overlapping THIS range (v2 frames
    can differ per take); the size measured for the run is kept only for the same position.
    Otherwise: the speakers.json of the same source (its faceTrack block, else its face), else the
    heuristic on this range (+-2 s), else method none (legacy crop). A presenter who moves between
    takes (AtomX 14 s vs 212 s) is followed range by range."""
    if args.face:
        return fc
    if args.edit:
        rf = edit_face.face_from_edit(args.edit, args.source, args.take, (t0, t1))
        if fc.get("size") and (rf["x"], rf["y"]) == (fc.get("x"), fc.get("y")):
            rf["size"] = fc["size"]
        return rf
    if smap:
        track = [b for b in smap.get("faceTrack") or [] if _valid(b)]
        b = facelib.face_at(track, t0, t1) if track else None
        f = b or smap.get("face")
        if _valid(f):
            return {**f, "method": f.get("method", "auto"), "from": "speakers.json"}
    if args.no_auto_face:
        return {"x": None, "y": None, "method": "none"}
    auto = auto or facelib.auto_face
    return auto(args.source, max(0.0, t0 - 2.0), t1 + 2.0) or {"x": None, "y": None, "method": "none"}


def range_words(a, sr: int, t0: float, t1: float, hotwords: str, language: str) -> tuple[list[dict], float | None, float | None]:
    """(words, onset, offset) of a range, all in seconds of the raw file.

    The first word of a clip is where Whisper's times are worst: it hears speech begin at the first
    frame. So the clip starts LEAD_CONTEXT s earlier, on real audio, and the words whose middle falls
    in that context are dropped (they belong to what comes before the range); then the first word that
    is left starts at the energy onset when the onset falls inside it. ``startShiftMs`` says how far it
    moved."""
    lead = min(LEAD_CONTEXT, t0)
    words = speech.transcribe(a[int((t0 - lead) * sr):int(t1 * sr)], hotwords, language)
    for w in words:
        w["start"] += t0 - lead
        w["end"] += t0 - lead
    words = [w for w in words if (w["start"] + w["end"]) / 2 >= t0]
    on, off = audio.speech_edges(a[int(t0 * sr):int(t1 * sr)], sr, thr=ONSET_THR)
    if on is None:
        return words, None, None
    on, off = on + t0, off + t0
    if words:
        first = words[0]
        start = max(first["start"], t0)
        if start < on < first["end"] - 0.02:
            start = on
        if start != first["start"]:
            first["startShiftMs"] = int(round((start - first["start"]) * 1000))
            first["start"] = start
    return words, on, off


def face_label(f: dict) -> str:
    """'face 540,700 auto/haar' for the log: where a strip is centred and who said so."""
    if f.get("x") is None:
        return "sem rosto: recorte fixo antigo"
    how = f.get("method", "?") + (f"/{f['detector']}" if f.get("detector") else "")
    return f"rosto {f['x']:.0f},{f['y']:.0f} {how}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source", help="raw video")
    ap.add_argument("ranges", nargs="+",
                    help="START:END in seconds of the raw, with about 0.5 s of slack around the speech")
    ap.add_argument("--work", required=True, help="work folder: report and gaze strips; speakers.json is read from it")
    ap.add_argument("--threshold", type=float, default=None,
                    help="flag words below this dB (default: from speakers.json of the same source, else -27)")
    ap.add_argument("--margin", type=float, default=0.3, help="silence kept before/after the speech")
    ap.add_argument("--hotwords", default="",
                    help="names and terms that help Whisper, separated by spaces (e.g. brand names)")
    ap.add_argument("--language", default="pt", help="language of the speech for Whisper (default pt)")
    ap.add_argument("--face", default=None, help="x,y of the face in the decoded (rotated) raw frame")
    ap.add_argument("--edit", default=None, help="edit.json whose frame.face locates the face (per range: the take it overlaps)")
    ap.add_argument("--take", default=None, help="with --edit: use this take's frame for every range")
    ap.add_argument("--no-auto-face", action="store_true", help="do not run the automatic face detection (Haar or skin heuristic)")
    ap.add_argument("--strip-frac", type=float, default=None, help="gaze strip side as a fraction of the frame height")
    ap.add_argument("--no-motion", action="store_true", help="skip the mouth-motion measurement")
    args = ap.parse_args()

    work = Path(args.work); (work / "gaze").mkdir(parents=True, exist_ok=True)
    ranges = [parse_range(r) for r in args.ranges]
    smap = speaker_map(work, args.source)
    threshold, thr_from = pick_threshold(args.threshold, smap)
    fw, fh, hdr = facelib.probe_frame(args.source)
    fc = pick_face(args, smap, (min(r[0] for r in ranges), max(r[1] for r in ranges)))
    media_tools.log(f"threshold {threshold:.1f} dB ({thr_from}); face: "
                    + (f"{fc['x']:.0f},{fc['y']:.0f} ({fc['method']})" if fc.get("x") is not None else "per range"))

    full = work / "source16k.wav"
    if not full.exists():
        audio.extract_wav(args.source, full)
    a, sr = audio.read_wav(full)
    report = []
    for rng, (t0, t1) in zip(args.ranges, ranges):
        words, on, off = range_words(a, sr, t0, t1, args.hotwords, args.language)
        measure_levels(words, a, sr)
        item = {"range": rng, "words": words, "threshold": threshold}
        if on is None:
            item["warning"] = f"no speech above {ONSET_THR:.0f} dB"
        else:
            # look for other speech just outside the presenter's phrase (dictation before/after)
            env = audio.envelope(a, sr, 0.01)
            def loud(x0, x1):
                seg = env[max(0, int(x0 * 100)):max(0, int(x1 * 100))]
                return bool(len(seg)) and float(seg.max()) > -40
            s = on - args.margin; e = off + args.margin
            warn = []
            if loud(s, on - 0.05):
                warn.append("speech inside the lead-in margin: shrink it or check for dictation")
            if loud(off + 0.05, e):
                warn.append("speech inside the tail margin: shrink it or check for dictation")
            low = [w["text"] for w in words if w["db"] < threshold]
            if low:
                warn.append(f"words below {threshold:.1f} dB (possible off-camera voice): {' '.join(low)}")
            item.update({"onset": round(on, 2), "offset": round(off, 2), "suggestStart": round(s, 2), "suggestEnd": round(e, 2), "warnings": warn})
        strip = work / "gaze" / f"gaze_{t0:.1f}-{t1:.1f}.png"
        rfc = range_face(args, fc, smap, t0, t1)
        if rfc.get("x") is not None:
            rbox = facelib.strip_box(rfc["x"], rfc["y"], fw, fh, args.strip_frac, rfc.get("size"))
            facelib.write_strip(args.source, t0, t1, rbox, strip, hdr=hdr)
            if not args.no_motion:
                # the relative scale needs still moments: measure with MOTION_CONTEXT s around the
                # range, where the presenter usually listens to the next dictated line
                motion = facelib.mouth_motion(args.source, max(0.0, t0 - MOTION_CONTEXT), t1 + MOTION_CONTEXT, rfc, fh)
                for w in words:
                    v = facelib.span_mean(motion, w["start"], w["end"])
                    w["mouthMotion"] = None if v is None else round(v, 2)
        else:
            n = max(1, int((t1 - t0) * 4))
            media_tools.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t0}", "-t", f"{t1 - t0}", "-i", args.source, "-vf",
                             LEGACY_STRIP.format(n=n), "-frames:v", "1", str(strip)])
        item["gaze"] = str(strip)
        item["face"] = rfc
        report.append(item)
        media_tools.log(f"\n== {rng}")
        media_tools.log("   " + " ".join(f"{w['text']}[{w['start']:.2f} {w['db']:.0f}"
                                    + (f" m{w['mouthMotion']:.1f}" if w.get("mouthMotion") is not None else "") + "]"
                                    for w in words))
        if "onset" in item:
            media_tools.log(f"   speech {item['onset']}-{item['offset']}  -> suggested take {item['suggestStart']}-{item['suggestEnd']}")
        for wmsg in item.get("warnings", []) + ([item["warning"]] if "warning" in item else []):
            media_tools.log("   ! " + wmsg)
        media_tools.log(f"   gaze strip: {strip} ({face_label(rfc)})")
    (work / "takes.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
