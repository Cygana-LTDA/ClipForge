"""Candidate frames for a cover (thumbnail): a contact sheet of N frames, HDR handled.

Usage (from the repository root):
    python verticalad/scripts/recorte/cover_frames.py "<raw or base.mp4>" --out <folder>
        [--from 6.0 --to 9.0] [--count 24] [--pick 7.8] [--edit <edit.json>]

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
- With --edit, for a raw of an ad whose `grade` is a clipforge.grade: the frames leave in the colour of the video, conversion
  and look, which adcolor.py decides (docs/index.html#cor-anuncio). An ad with a look of its own keeps the cover of always: the
  tonemap above and no look, byte for byte. The base.mp4 already has the colour, so it goes without --edit.
Never overwrites: an existing output is an error (exit 2).
"""
from __future__ import annotations

import argparse
import bisect
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import adcolor  # noqa: E402
import adlib  # noqa: E402
from media import matte  # noqa: E402
from media import media_tools  # noqa: E402

TONEMAP = ("libplacebo=tonemapping=bt.2446a:colorspace=bt709:color_primaries=bt709:color_trc=bt709:"
           "range=tv:format=yuv420p")
COLS = 6
# Left to itself, FFmpeg makes the RGB of the PNG one level darker than the video (measured in blocks, 26/12/2026).
EXACT_RGB = "scale=flags=bicubic+accurate_rnd+full_chroma_int,format=rgb24"


def frame_filter(hdr: bool) -> str:
    return TONEMAP if hdr else "null"


def shown_at(ed: adlib.Edit, source_id: str, t: float) -> int | None:
    """The frame of the ad that shows second `t` of a source, None when no take does."""
    found = shown_in(ed, source_id, t)
    return found and found[1]


def shown_in(ed: adlib.Edit, source_id: str, t: float) -> tuple[adlib.Take, int] | None:
    """The take that shows second `t` of a source, with the frame of the ad."""
    for i, k in enumerate(ed.takes):
        if k.video_source != source_id:
            continue
        lead = int(round(ed.lead * ed.fps)) if i == 0 else 0       # the first plate starts under the intro
        count, ramp, step = k.frames + lead, k.video_ramp, 1 / ed.fps
        if ramp:
            times = [k.video_start + s for s in adlib.ramp_times(count, ed.fps, ramp["end"] - k.video_start, ramp["from"], ramp["to"])]
            step *= max(1.0, ramp["from"], ramp["to"])
        elif k.video_freeze:
            times = [k.video_start]
        else:
            times = [k.video_start + (n - lead) / ed.fps for n in range(count)]
        at = bisect.bisect_left(times, t)
        near = min((n for n in (at - 1, at) if 0 <= n < len(times)), key=lambda n: abs(times[n] - t))
        if abs(times[near] - t) <= step / 2 + 1e-6:
            return k, int(round(k.out * ed.fps)) + (0 if k.video_freeze else near - lead)
    return None


def ad_colour(edit: str, src: Path, hdr: bool):
    """filter(second) that gives a frame of `src` the colour of the ad, or None for an ad with a look of its own."""
    ed = adlib.load_edit(edit)
    grade = ed.data.get("grade")
    if not adcolor.is_document(grade):
        return None
    source = next((s for s in ed.sources.values() if s.path.resolve() == src.resolve()), None)
    if source is None:
        raise ValueError(f"{src.name} não é uma fonte de {edit}, e só as gravações recebem a cor do anúncio. "
                         "Se for o base.mp4 ou o vídeo pronto, que já têm a cor, tire o --edit.")
    adcolor.check(ed)
    tonemap = source.tonemap == "on" or source.tonemap == "auto" and hdr
    last = adcolor.last_key(grade)

    def colour(t: float) -> str:
        take, clock = shown_in(ed, source.id, t) or (None, None)
        if not last:
            clock = 0
        elif clock is None:
            media_tools.log(f"! capa: o segundo {t:g} não aparece no vídeo, e a cor dele é animada; usei a cor do último quadro-chave")
            clock = last
        return f"{adcolor.picture(ed, source, tonemap, clock, take and take.grade)},{EXACT_RGB}"
    adcolor.picture(ed, source, tonemap, last)         # what is wrong with a source that no take uses, `check` does not see
    return colour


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
    ap.add_argument("--edit", metavar="EDIT.json",
                    help="give the frames of a raw the colour of this ad, when its grade is a clipforge.grade")
    args = ap.parse_args(argv)
    src, out = Path(args.source), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if matte.is_still(src):
        target = out / f"{src.stem}.png"
        if target.exists():
            print(f"cover_frames: {target} exists; not overwriting", file=sys.stderr)
            return 2
        matte.still_png(src, target)
        print(f"{target} (foto, sem prancha{'; a cor do anúncio não se aplica a fotos' if args.edit else ''})")
        return 0
    hdr = media_tools.is_hdr(str(src))
    try:
        colour = ad_colour(args.edit, src, hdr) if args.edit else None
    except (FileNotFoundError, ValueError) as e:
        print(f"cover_frames: {e}", file=sys.stderr)
        return 2
    filter_at = colour or (lambda t: frame_filter(hdr))
    if args.pick is not None:
        target = out / f"rosto-{args.pick:g}s.png"
        if target.exists():
            print(f"cover_frames: {target} exists; not overwriting", file=sys.stderr)
            return 2
        media_tools.run(["ffmpeg", "-v", "error", "-ss", f"{args.pick:.3f}", "-i", str(src), "-frames:v", "1",
                         "-vf", filter_at(args.pick), str(target)])
        print(f"{target} ({'cor do anúncio' if colour else 'HDR -> SDR bt.2446a' if hdr else 'SDR'})")
        return 0
    meta = media_tools.ffprobe_json(str(src))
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
        media_tools.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(src), "-frames:v", "1", "-vf",
                         f"{filter_at(t)},scale=270:-2", str(cell)])
        cells.append(cell)
    rows = (len(cells) + COLS - 1) // COLS
    ins = [x for c in cells for x in ("-i", str(c))]
    layout = "|".join(f"{'+'.join(['w0'] * (i % COLS)) or '0'}_{'+'.join(['h0'] * (i // COLS)) or '0'}" for i in range(len(cells)))
    flt = f"xstack=inputs={len(cells)}:layout={layout}:fill=black" if len(cells) > 1 else "null"
    media_tools.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", flt, str(sheet)])
    for c in cells:
        c.unlink(missing_ok=True)
    info.write_text(json.dumps({"source": str(src), "hdr": hdr, **({"edit": str(args.edit)} if colour else {}), "columns": COLS, "rows": rows, "times": times},
                               indent=1), encoding="utf-8")
    print(f"{sheet}: {len(times)} quadros de {times[0]:.2f} a {times[-1]:.2f} s ({COLS} por linha); tempos em {info}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
