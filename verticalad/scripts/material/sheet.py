"""Contact sheets of a long raw: one frame every N seconds, the raw time written on each frame.

Usage (from the repository root):
    python verticalad/scripts/material/sheet.py "<bruto>" [--every 4] [--range a:b]
        [--grid 100] [--width 270] [--cols 6] [--rows 5] [--work <pasta>] [--brand <slug> | --font F]
        [--tonemap auto|on|off]

Why: ingest.py only makes sheets for a zip of short takes. Shiva Switch parte 2 (09/12/2026) had a
2-min POV raw: the sheets were made by hand with FFmpeg, the build's tonemap chain copied,
drawtext and drawgrid. On Windows, drawtext without fontfile fails with «Fontconfig error» and the
sheet came out empty, and that FFmpeg no longer takes -vsync (-fps_mode replaced it).

Every sampled frame goes through what the build does to a v2 source before frame.scale/crop
(layer_plan.NORMALIZE_WIDTH plate, media_tools.TONEMAP_HDR when layer_plan.wants_tonemap says so), then gets:
- its raw time in seconds at the top left («83.40 s», ready for takes[].start/end), drawn with a
  font of the Skill (a brand kit font, or --font) passed as fontfile, never through fontconfig;
- with --grid N, lines every N px of the 1080-wide plate and their values on the bottom and
  right edges. For a vertical raw (1080x1920 after normalization) at frame.scale 1 and crop 0,
  plate pixels are output pixels: read caption y, card boxes and frame.face off the grid.
  Otherwise output = plate * frame.scale - (cropX, cropY).
Frames are sampled as the first frame at or after a, a + every, ... (one per `every` window, no
drift over a long raw), and the label is that frame's own time. One FFmpeg pass decodes the range.

Writes <work>/sheets/<raw stem>[_a-b]_NN.jpg (cols x rows frames each, old pages of the same name
removed) and <raw stem>[_a-b].json with the time of every cell. Default --work:
artifacts/vertical-ad/_sheets.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import ad_files  # noqa: E402
import adcolor  # noqa: E402
import layer_plan  # noqa: E402
import module_home  # noqa: E402
from media import media_tools  # noqa: E402

TIME_SIZE = 64            # px on the 1080-wide plate (16 px on a 270-wide thumbnail)
GRID_LABEL_SIZE = 40
GRID_LABEL_MIN = 200      # grid values are written at most every ~200 px so they stay legible
SYSTEM_FONTS = ("C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf")


def find_font(brand: str | None = None, font: str | None = None) -> Path:
    """--font, else the brand kit's font (brands/<slug>/brand.json), else the first kit font of the
    Skill, else a system font. drawtext without fontfile needs fontconfig, which fails on Windows."""
    if font:
        p = Path(font)
        if not p.is_file():
            raise SystemExit(f"sheet: --font {font} not found")
        return p.resolve()
    brands = module_home.BRANDS_DIR
    if brand:
        bj = brands / brand / "brand.json"
        if not bj.is_file():
            raise SystemExit(f"sheet: brand {brand!r} not found in {brands}")
        return (bj.parent / json.loads(bj.read_text(encoding="utf-8"))["font"]["file"]).resolve()
    kit = sorted(brands.glob("*/fonts/*.ttf"))
    if kit:
        return kit[0].resolve()
    sys_font = next((Path(f) for f in SYSTEM_FONTS if Path(f).is_file()), None)
    if sys_font is None:
        raise SystemExit("sheet: no font file found; pass --font")
    return sys_font


def parse_range(text: str | None, duration: float) -> tuple[float, float]:
    """'a:b' seconds of the raw ('a:' to the end). Errors instead of clamping a typo."""
    if not text:
        return 0.0, duration
    m = re.fullmatch(r"\s*([0-9]*\.?[0-9]+)\s*:\s*([0-9]*\.?[0-9]+)?\s*", text)
    if not m:
        raise SystemExit(f"sheet: --range must be a:b in seconds, got {text!r}")
    a = float(m.group(1))
    b = float(m.group(2)) if m.group(2) else duration
    if not 0 <= a < b:
        raise SystemExit(f"sheet: --range {text!r}: start must be >= 0 and before the end")
    if a >= duration:
        raise SystemExit(f"sheet: --range starts at {a} s but the raw lasts {duration:.2f} s")
    return a, min(b, duration)


def sample_times(a: float, b: float, every: float) -> list[float]:
    n = int(math.floor((b - a) / every + 1e-6)) + 1
    return [round(a + i * every, 3) for i in range(n) if a + i * every < b - 1e-6 or i == 0]


def time_label(offset: float) -> str:
    """drawtext text: the raw time in seconds with two decimals. `t` is the frame's own time from
    the range start (the input seek maps a to 0), so the start is added. Centiseconds are rounded
    once so 83.4 does not print as 83.39."""
    c = f"round((t+{offset:.4f})*100)"
    return (f"text='%{{eif\\:trunc({c}/100)\\:d}}.%{{eif\\:{c}-100*trunc({c}/100)\\:d\\:2}} s'")


def frame_filters(plate: tuple[int, int], tonemap: bool, offset: float, every: float, font: Path,
                  grid: int | None, width: int, convert: str = "") -> list[str]:
    """The per-frame filter chain: sample, normalize like the build, tonemap, label, grid, shrink."""
    pw, ph = plate
    ff_font = f"fontfile={media_tools.ff_value(str(font))}"
    # the first frame of each `every` window (frame times are not exact multiples: +0.5 ms)
    win = f"floor((t+0.0005)/{every:g})"
    vf = [f"select='isnan(prev_selected_t)+gte({win},floor((prev_selected_t+0.0005)/{every:g})+1)'",
          f"scale={layer_plan.NORMALIZE_WIDTH}:-2:flags=lanczos", *media_tools.to_sdr(tonemap, convert)]
    if grid:
        vf.append(f"drawgrid=w={grid}:h={grid}:t=2:c=white@0.45")
        step = grid * max(1, round(GRID_LABEL_MIN / grid))
        box = "box=1:boxcolor=black@0.55:boxborderw=4:fontcolor=white"
        for x in range(step, pw - 100, step):          # no value cut by the right edge
            vf.append(f"drawtext={ff_font}:text='{x}':fontsize={GRID_LABEL_SIZE}:{box}:x={x}+6:y=h-th-10")
        for y in range(step, ph - 40, step):
            vf.append(f"drawtext={ff_font}:text='{y}':fontsize={GRID_LABEL_SIZE}:{box}:x=w-tw-10:y={y}+6")
    vf.append(f"drawtext={ff_font}:{time_label(offset)}:fontsize={TIME_SIZE}:fontcolor=white:"
              "box=1:boxcolor=black@0.65:boxborderw=12:x=20:y=20")
    vf.append(f"scale={width}:-2:flags=area")
    return vf


def make_sheets(src: Path, work: Path, *, every: float = 4.0, rng: str | None = None, grid: int | None = None,
                width: int = 270, cols: int = 6, rows: int = 5, brand: str | None = None, font: str | None = None,
                tonemap: str = "auto", edit: str | None = None) -> dict:
    if every <= 0:
        raise SystemExit("sheet: --every must be > 0")
    if not 90 <= width <= layer_plan.NORMALIZE_WIDTH:
        raise SystemExit(f"sheet: --width must be 90-{layer_plan.NORMALIZE_WIDTH}")
    if grid is not None and not 20 <= grid <= 1000:
        raise SystemExit("sheet: --grid must be 20-1000 px")
    if cols < 1 or rows < 1:
        raise SystemExit("sheet: --cols and --rows must be >= 1")
    if tonemap not in media_tools.TONEMAPS:
        raise SystemExit(f"sheet: --tonemap must be one of {', '.join(media_tools.TONEMAPS)}")
    if not src.is_file():
        raise SystemExit(f"sheet: {src} not found")
    probe = media_tools.probe_source(str(src))
    duration = float(media_tools.ffprobe_json(str(src)).get("format", {}).get("duration") or 0.0)
    if duration <= 0:
        raise SystemExit(f"sheet: {src} has no duration")
    a, b = parse_range(rng, duration)
    times = sample_times(a, b, every)
    plate = layer_plan.normalized_size(probe["width"], probe["height"])
    tm = layer_plan.wants_tonemap(tonemap, probe["hdr"])
    fnt = find_font(brand, font)

    out_dir = work / "sheets"
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = src.stem + (f"_{a:g}-{b:g}" if rng else "")
    page = re.compile(re.escape(stem) + r"_[0-9]{2,}\.jpg")
    for old in out_dir.iterdir():                # only this raw's previous pages: a shorter run
        if page.fullmatch(old.name):             # must not leave stale ones behind
            old.unlink()
    if len(times) <= cols * rows:
        # a single page shrinks to its frames (6 frames on a 6x5 grid left 4 empty rows)
        cols, rows = min(cols, len(times)), math.ceil(len(times) / min(cols, len(times)))
    per = cols * rows
    vf = frame_filters(plate, tm, a, every, fnt, grid, width, adcolor.raw(edit, src, tm) if edit else "")
    vf.append(f"tile={cols}x{rows}:padding=4:margin=4:color=0x202020")
    cmd = ["ffmpeg", "-v", "error", "-y"]
    if rng:
        cmd += ["-ss", f"{a:.3f}", "-t", f"{b - a:.3f}"]
    # -fps_mode passthrough: one image per tile frame, no duplicates (this FFmpeg dropped -vsync)
    cmd += ["-i", str(src), "-an", "-sn", "-dn", "-vf", ",".join(vf), "-fps_mode", "passthrough",
            "-q:v", "3", "-start_number", "1", str(out_dir / f"{stem}_%02d.jpg")]
    media_tools.run(cmd)
    files = sorted(p for p in out_dir.iterdir() if page.fullmatch(p.name))
    sheets = []
    for i, f in enumerate(files):
        cells = [{"col": j % cols, "row": j // cols, "t": t} for j, t in enumerate(times[i * per:(i + 1) * per])]
        sheets.append({"file": f.name, "cells": cells})
    doc = {"source": str(src.resolve()), "range": [a, round(b, 3)], "every": every, "tonemap": tm,
           "grid": grid, "plate": list(plate), "thumbWidth": width, "cols": cols, "rows": rows,
           "font": str(fnt), "frames": len(times), "sheets": sheets}
    (out_dir / f"{stem}.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    return doc


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("raw", help="raw video (MOV/MP4)")
    ap.add_argument("--every", type=float, default=4.0, help="seconds between frames (default 4)")
    ap.add_argument("--range", dest="rng", help="a:b seconds of the raw (a: = to the end)")
    ap.add_argument("--grid", type=int, help="grid every N px of the 1080-wide plate")
    ap.add_argument("--width", type=int, default=270, help="thumbnail width (default 270)")
    ap.add_argument("--cols", type=int, default=6, help="frames per row (default 6)")
    ap.add_argument("--rows", type=int, default=5, help="rows per page (default 5)")
    ap.add_argument("--work", default=str(ad_files.REPO / "artifacts" / "vertical-ad" / "_sheets"),
                    help="the sheets go to WORK/sheets (default artifacts/vertical-ad/_sheets)")
    ap.add_argument("--brand", help="brand kit whose font labels the frames (default: a kit font of the Skill)")
    ap.add_argument("--font", help="font file for the labels (overrides --brand)")
    ap.add_argument("--tonemap", default="auto", help="auto (HDR sources), on or off, as in edit.json")
    ap.add_argument("--edit", metavar="EDIT.json", help="show the raw through the HDR or Log conversion of this ad's grade")
    args = ap.parse_args(argv)
    try:
        doc = make_sheets(Path(args.raw), Path(args.work), every=args.every, rng=args.rng, grid=args.grid,
                          width=args.width, cols=args.cols, rows=args.rows, brand=args.brand, font=args.font,
                          tonemap=args.tonemap, edit=args.edit)
    except (RuntimeError, ValueError) as e:      # FFmpeg failed (its stderr is in the message), or the ad's grade does not fit this raw
        print(f"sheet: {e}", file=sys.stderr)
        return 1
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out = Path(args.work) / "sheets"
    print(f"{doc['frames']} quadros de {doc['range'][0]:g} a {doc['range'][1]:g} s, a cada {doc['every']:g} s"
          f"{' (tonemap HDR)' if doc['tonemap'] else ''}{f', grade {args.grid} px' if args.grid else ''}")
    for s in doc["sheets"]:
        c = s["cells"]
        print(f"-> {out / s['file']}  ({c[0]['t']:g}-{c[-1]['t']:g} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
