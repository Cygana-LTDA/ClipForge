"""Where is the presenter's face in a raw take? Face-centred gaze strips and mouth motion.

This is the command, and what reads an ``edit.json``. Finding the face, the strips and the mouth are media/face.py, for every module.
Coordinates are always pixels of the DECODED raw frame, rotation applied. ``resolve_face`` answers in this order:

- ``manual``: ``--face x,y`` given by whoever looked at the take (most reliable);
- ``edit``: ``frame.face`` of an ``edit.json`` (v1 or v2, read with adlib.load_edit; the effective
  frame of one take), converted from the output frame back to the raw frame (``face_from_edit``);
- ``auto``: the detector or the heuristic of media/face.py. Check the preview (``--preview face.png``) or pass
  ``--face``/``--edit`` when it matters.

usage: .venv/Scripts/python.exe verticalad/scripts/comum/face.py SOURCE
       [--start S --end E] [--face x,y | --edit edit.json [--take R1]] [--preview face.png]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and the repository on sys.path)
import adlib
from media import face as raw_face
from media import media_tools

# v2 plates are normalised to this width before frame.scale/crop (build.py NORMALIZE_WIDTH).
NORMALIZE_WIDTH = 1080


def edit_face_to_raw(face_out, frame: dict, norm=1.0) -> tuple[float, float]:
    """Map ``frame.face`` (output pixels, before the per-take zoom) back to the decoded raw frame.

    The base plate does ``scale=iw*S:ih*S`` then ``crop=1080:1920:cropX:cropY`` (build.py,
    contract clipforge.vertical-ad-edit), so ``plate = (out + crop) / S``. The per-take zoom is
    centred on the face, so the face does not move and the zoom is ignored here. In v1 the plate
    IS the decoded raw frame (``norm`` = 1). In v2 the raw frame was first normalised to 1080 px
    wide; ``norm`` = raw/normalised size (one number, or (x, y) factors) undoes that.
    Missing fields take adlib.FRAME_DEFAULTS, the same defaults the render uses."""
    if not isinstance(face_out, (list, tuple)) or len(face_out) != 2:
        raise ValueError("frame.face must be [x, y]")
    scale = float(frame.get("scale", adlib.FRAME_DEFAULTS["scale"]))
    if scale <= 0:
        raise ValueError("frame.scale must be > 0")
    cx = float(frame.get("cropX", adlib.FRAME_DEFAULTS["cropX"]))
    cy = float(frame.get("cropY", adlib.FRAME_DEFAULTS["cropY"]))
    kx, ky = (norm, norm) if isinstance(norm, (int, float)) else norm
    fx, fy = float(face_out[0]), float(face_out[1])
    return (fx + cx) / scale * kx, (fy + cy) / scale * ky


def normalisation(frame_w: int, frame_h: int) -> tuple[float, float]:
    """raw / normalised factors of a v2 source (normalised height rounded to even, like the
    ``scale=1080:-2`` filter of build.py)."""
    nh = int(round(frame_h * NORMALIZE_WIDTH / frame_w / 2.0)) * 2
    return frame_w / NORMALIZE_WIDTH, frame_h / nh


def pick_take(ed, source: str | None, take: str | None = None, window: tuple[float, float] | None = None):
    """The take whose effective frame describes ``source`` (in ``window``), or None.

    ``take`` (an id) wins and must use ``source`` when both are given. Otherwise: the takes cut
    from ``source`` (any take when ``source`` is None), the one overlapping ``window`` the most, or
    the first of them. None when no take uses ``source`` (e.g. a v1 edit made on a concatenation
    of several raws, like Pixel's ``fonte/pixel-takes.mov``)."""
    want = Path(source).resolve() if source is not None else None

    def uses(k) -> bool:
        return want is None or (k.source_path is not None and Path(k.source_path).resolve() == want)

    if take is not None:
        k = ed.take(take)                     # KeyError for an unknown id
        if not uses(k):
            raise ValueError(f"take {take} is cut from {k.source_path}, not from {source}")
        return k
    cands = [k for k in ed.takes if uses(k)]
    if not cands:
        return None
    if window is not None:
        t0, t1 = window
        best = max(cands, key=lambda k: min(k.end, t1) - max(k.start, t0))
        if min(best.end, t1) - max(best.start, t0) > 0:
            return best
    return cands[0]


def face_from_edit(edit_path: str | Path, source: str | None = None, take: str | None = None,
                   window: tuple[float, float] | None = None) -> dict:
    """``{x, y, method: 'edit', take}`` in raw pixels of ``source`` (default: the chosen take's).

    Reads the edit with adlib.load_edit (v1 and v2 validated the same way as the render). The
    face is the take's EFFECTIVE frame (defaults < global frame < takes[].frame in v2), so with
    per-take frames the take matters: pass ``take`` or a ``window`` of the raw file. In v2 the
    1080-wide normalisation of the source is undone. A face that only comes from the defaults
    is an error: build.py renders with [648, 690], but a default is not a measurement.
    """
    ed = adlib.load_edit(edit_path)
    k = pick_take(ed, source, take, window)
    if k is not None:
        frame = k.frame
        explicit = "face" in (ed.data.get("frame") or {}) or "face" in (k.frame_override or {})
    else:
        frame = {**adlib.FRAME_DEFAULTS, **(ed.data.get("frame") or {})}
        explicit = "face" in (ed.data.get("frame") or {})
    if not explicit:
        raise ValueError(f"{ed.path}: frame.face is missing" + (f" (take {k.id})" if k is not None else ""))
    src = source if source is not None else (str(k.source_path) if k is not None and k.source_path else None)
    if src is None:
        raise ValueError(f"{ed.path}: no source to map the face onto; pass SOURCE")
    w, h, _ = raw_face.probe_frame(src)
    norm = normalisation(w, h) if ed.version >= 2 else 1.0
    x, y = edit_face_to_raw(frame["face"], frame, norm)
    raw_face.check_inside(x, y, w, h, "frame.face converted to the raw frame")
    out = {"x": round(x, 1), "y": round(y, 1), "method": "edit", "take": None if k is None else k.id}
    if k is None:
        # the edit was made on another file (e.g. a concatenation): same camera set-up assumed
        out["sourceMatches"] = False
    return out


def resolve_face(source: str, face: str | None = None, edit: str | None = None, window: tuple[float, float] | None = None,
                 auto: bool = True, measure_size: bool = False, take: str | None = None) -> dict:
    """Precedence: manual > edit > auto > none. Always returns a dict with ``method``. All but the edit is media/face.py find_face."""
    if face or not edit:
        return raw_face.find_face(source, face, window, auto, measure_size)
    raw_face.probe_frame(source)        # a video that does not open is the first thing to say, before what the edit has wrong
    out = face_from_edit(edit, source, take, window)
    return raw_face.with_measured_size(out, source, window) if measure_size else out


def detector_summary(takes: list[dict]) -> dict:
    """Who found the face of each take of a caption × face report (capface.check): ``available``
    (``haar`` or ``skin``: what this machine has) and the take ids per answer: ``haar``, ``edit``
    (frame.face plus the skin around it), ``skin`` (the colour heuristic alone) and ``none``. A review
    that says "no caption over the face" is worth as much as the detector behind it."""
    names = {"detector": "haar", "edit": "edit", "auto": "skin", None: "none"}
    out = {"available": "haar" if raw_face.face_detector() is not None else "skin", "haar": [], "edit": [], "skin": [], "none": []}
    for t in takes:
        out[names.get(t.get("method"), "none")].append(t["take"])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("source", help="raw video")
    ap.add_argument("--start", type=float, default=None, help="first second analysed (default: start of the video)")
    ap.add_argument("--end", type=float, default=None, help="last second analysed (default: end of the video)")
    ap.add_argument("--face", default=None, help="x,y in the decoded (rotated) raw frame")
    ap.add_argument("--edit", default=None, help="edit.json whose frame.face is converted to the raw frame")
    ap.add_argument("--take", default=None, help="with --edit: use this take's frame (v2 frames can differ per take)")
    ap.add_argument("--preview", default=None, help="PNG with the face and strip boxes drawn")
    args = ap.parse_args()
    fw, fh, _ = raw_face.probe_frame(args.source)
    dur = float(media_tools.ffprobe_json(args.source)["format"]["duration"])
    t0 = args.start if args.start is not None else 0.0
    t1 = args.end if args.end is not None else dur
    face = resolve_face(args.source, args.face, args.edit, (t0, t1), take=args.take)
    media_tools.log(json.dumps({"frame": [fw, fh], **face}, ensure_ascii=False))
    if args.preview:
        raw_face.write_preview(args.source, (t0 + t1) / 2, face, Path(args.preview))
        media_tools.log(f"preview: {args.preview}")


if __name__ == "__main__":
    main()
