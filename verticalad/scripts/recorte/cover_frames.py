"""Candidate frames for a cover (thumbnail): a contact sheet of N frames, HDR handled.

Usage (from the repository root):
    python verticalad/scripts/recorte/cover_frames.py "<raw or base.mp4>" --out <folder>
        [--from 6.0 --to 9.0] [--count 24] [--pick 7.8]

Why: the cover rules (rostos de boca fechada escolhidos em prancha, 03/12; plano médio nítido e
tonemap bt.2446a em vídeo HDR, 04/12) were applied by hand in each video folder, with copies of a
one-off generator. The approved Pixel cover of 04/12 came from a raw HLG frame converted with
libplacebo bt.2446a: bt.2390 blew out the forehead and FFmpeg without tonemapping left it washed out.

- Without --pick: writes <out>/prancha.jpg (6 columns, frames evenly spread over [from, to]) and
  <out>/prancha.json with the time of each cell (row-major), for choosing a frame by eye.
- With --pick T: writes <out>/rosto-<T>s.png, the full-size frame at T, tonemapped when the source is
  HDR (HLG/PQ), ready for covers/cover.js (`image`).
- A photo (HEIC from the iPhone, JPG, PNG...): writes <out>/<name>.png at full size, with or without
  --pick. The iPhone HEIC is a grid of 512 px HEVC tiles: FFmpeg 9.1 assembles the grid itself but
  refuses any filter on it, so the photo is decoded with no filter (matte.still_png). It is SDR (the
  cover of the Cygana react, IMG_0244, 2268x4032).
Never overwrites: an existing output is an error (exit 2).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import adlib  # noqa: E402
import matte  # noqa: E402

TONEMAP = ("libplacebo=tonemapping=bt.2446a:colorspace=bt709:color_primaries=bt709:color_trc=bt709:"
           "range=tv:format=yuv420p")
COLS = 6


def frame_filter(hdr: bool) -> str:
    return TONEMAP if hdr else "null"


def sheet_times(start: float, end: float, count: int) -> list[float]:
    if count < 1 or end <= start:
        raise ValueError("--count must be >= 1 and --to after --from")
    if count == 1:
        return [round(start, 3)]
    step = (end - start) / (count - 1)
    return [round(start + i * step, 3) for i in range(count)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("source", help="raw video, base.mp4 or photo")
    ap.add_argument("--out", required=True, help="folder for the sheet, the chosen frame or the converted photo")
    ap.add_argument("--from", dest="start", type=float, default=0.0, help="first second of the sheet (default 0)")
    ap.add_argument("--to", dest="end", type=float, default=None,
                    help="last second of the sheet (default: end of the video)")
    ap.add_argument("--count", type=int, default=24, help="frames in the sheet (default 24)")
    ap.add_argument("--pick", type=float, default=None,
                    help="write the full-size frame at this second instead of the sheet")
    args = ap.parse_args(argv)
    src, out = Path(args.source), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if matte.is_still(src):
        target = out / f"{src.stem}.png"
        if target.exists():
            print(f"cover_frames: {target} exists; not overwriting", file=sys.stderr)
            return 2
        matte.still_png(src, target)
        print(f"{target} (foto, sem prancha)")
        return 0
    hdr = adlib.is_hdr(str(src))
    if args.pick is not None:
        target = out / f"rosto-{args.pick:g}s.png"
        if target.exists():
            print(f"cover_frames: {target} exists; not overwriting", file=sys.stderr)
            return 2
        adlib.run(["ffmpeg", "-v", "error", "-ss", f"{args.pick:.3f}", "-i", str(src), "-frames:v", "1",
                   "-vf", frame_filter(hdr), str(target)])
        print(f"{target} ({'HDR -> SDR bt.2446a' if hdr else 'SDR'})")
        return 0
    meta = adlib.ffprobe_json(str(src))
    dur = float(meta.get("format", {}).get("duration") or 0.0)
    # the last decodable frame sits a frame before the container duration (a 9.000 s 60 fps take has
    # nothing at 9.0), so the sheet never asks for a time past it
    last = max(0.0, dur - 0.1) if dur else None
    end = args.end if args.end is not None else (last if last is not None else args.start + 0.1)
    if last is not None:
        end = min(end, last)
    times = sheet_times(args.start, end, args.count)
    sheet, info = out / "prancha.jpg", out / "prancha.json"
    if sheet.exists():
        print(f"cover_frames: {sheet} exists; not overwriting", file=sys.stderr)
        return 2
    cells = []
    for i, t in enumerate(times):
        cell = out / f"_cell{i:02d}.png"
        adlib.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(src), "-frames:v", "1", "-vf",
                   f"{frame_filter(hdr)},scale=270:-2", str(cell)])
        cells.append(cell)
    rows = (len(cells) + COLS - 1) // COLS
    ins = [x for c in cells for x in ("-i", str(c))]
    layout = "|".join(f"{'+'.join(['w0'] * (i % COLS)) or '0'}_{'+'.join(['h0'] * (i // COLS)) or '0'}" for i in range(len(cells)))
    flt = f"xstack=inputs={len(cells)}:layout={layout}:fill=black" if len(cells) > 1 else "null"
    adlib.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", flt, str(sheet)])
    for c in cells:
        c.unlink(missing_ok=True)
    info.write_text(json.dumps({"source": str(src), "hdr": hdr, "columns": COLS, "rows": rows, "times": times},
                               indent=1), encoding="utf-8")
    print(f"{sheet}: {len(times)} quadros de {times[0]:.2f} a {times[-1]:.2f} s ({COLS} por linha); tempos em {info}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
