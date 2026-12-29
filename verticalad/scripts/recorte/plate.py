"""Plate of a site react: the site full screen (renderer/site.cjs scroll) + the presenter cut out of
the background (a matte folder) in a corner + the presenter's audio for the same interval. The plate
enters an edit.json v2 as a source ("tonemap": "off"), and the Skill does captions, voice, music,
logo and review on top of it.

Usage (from the repository root):
    python verticalad/scripts/recorte/plate.py --matte <work>/matte/0249 \
        --site <work>/site/0249.mp4 --out <work>/plates/0249.mov [--scale 0.52 --x -30 --y 922] [--wait 600]

Inputs:
- --matte: folder with fgr.mp4 (foreground), pha.mp4 (alpha) and matte.json
  {"source": raw file, "start": s, "end": s, "frames": n} (the RVM matte of the batch, 30 fps);
- --site: the 1080x1920 site video with the SAME duration as the matte (one frame short is accepted:
  the last frame repeats). Its <site>.scroll.json, when present, is recorded in the plate's JSON.

Defaults are the layout approved for the Cygana react (07/12/2026): the site fills the screen, no
brand background or frame; the presenter at 52% in the bottom-left corner, against the bottom
(top of the head at ~y 1220), x -30. The right edge of the camera frame fades out over --feather px
(a hand leaving the camera frame would otherwise end in a straight line) and the alpha gets levels
(the chair back stayed half transparent at alpha ~10-100). Audio comes from the raw file in the
matte's interval, as PCM in MOV (no AAC encoder delay at the start). The plate is not levelled: the
build brings each take to -20 LUFS.

Writing is atomic: the plate goes to <out>.part and is renamed at the end, then <out>.json is written
(the «ready» marker). A killed run leaves no plate that looks finished (Cygana frente B, 07/12: a
0246.mov without the moov atom broke the build). --wait S waits up to S seconds for the inputs to be
ready (present, with no <file>.part being written), so a plate can be queued behind a site scroll.
Exit codes: 0 ok, 1 error, 2 refused (output exists without --overwrite, bad --out), 3 wait timeout.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
from media.safe_write import write_json  # noqa: E402


def dur(p: Path) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                 "default=nw=1:nk=1", str(p)], capture_output=True, text=True, check=True).stdout)


def part_of(p: Path) -> Path:
    return p.with_name(p.name + ".part")


def is_ready(p: Path) -> bool:
    """A file is ready when it exists and no <file>.part is being written next to it (site.cjs,
    plate.py and the build rename their output into place only when it is complete)."""
    return p.is_file() and not part_of(p).exists()


def wait_ready(paths: list[Path], timeout: float, poll: float = 1.0, log=print) -> None:
    """Wait until every path is ready, up to `timeout` seconds; TimeoutError names the missing ones."""
    t0 = time.monotonic()
    said = False
    while True:
        missing = [p for p in paths if not is_ready(p)]
        if not missing:
            return
        if time.monotonic() - t0 >= timeout:
            raise TimeoutError("não ficou pronto em %.0f s: %s" % (timeout, ", ".join(str(p) for p in missing)))
        if not said:
            log("aguardando: " + ", ".join(str(p) for p in missing))
            said = True
        time.sleep(poll)


def plate_filter(n: int, scale: float, x: int, y: int, feather: int, alpha_lo: int, alpha_hi: int) -> str:
    fw = round(1080 * scale / 2) * 2
    fh = round(1920 * scale / 2) * 2
    return (
        f"[3:v]format=gray,geq=lum='255*pow(min(1\\,(W-X)/{feather})\\,2)*(3-2*min(1\\,(W-X)/{feather}))'[edge];"
        f"[2:v]format=gray,lutyuv=y='clip((val-{alpha_lo})*255/({alpha_hi}-{alpha_lo})\\,0\\,255)'[p];"
        f"[p][edge]blend=all_mode=multiply[a];"
        f"[1:v][a]alphamerge,format=yuva444p,scale={fw}:{fh}:flags=lanczos[f];"
        f"[0:v]fps=30,scale=1080:1920,tpad=stop_mode=clone:stop=2,trim=end_frame={n}[s];"
        f"[s][f]overlay={x}:{y}:format=auto,format=yuv420p[v]"
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--matte", required=True, help="matte folder: fgr.mp4, pha.mp4 and matte.json")
    ap.add_argument("--site", required=True, help="1080x1920 video of the site, as long as the matte")
    ap.add_argument("--out", required=True, help="plate to write (.mov)")
    ap.add_argument("--scale", type=float, default=0.52, help="size of the presenter, 1 = full frame (default 0.52)")
    ap.add_argument("--x", type=int, default=-30, help="left edge of the presenter in output px (default -30)")
    ap.add_argument("--y", type=int, default=922, help="top edge of the presenter in output px (default 922)")
    ap.add_argument("--feather", type=int, default=220, help="px of the camera frame (before the scale)")
    ap.add_argument("--alpha-lo", type=int, default=120, help="alpha <= lo becomes 0")
    ap.add_argument("--alpha-hi", type=int, default=235, help="alpha >= hi becomes 255")
    ap.add_argument("--wait", type=float, default=0, metavar="S",
                    help="wait up to S seconds for the site and the matte to be ready")
    ap.add_argument("--overwrite", action="store_true", help="replace an existing plate")
    a = ap.parse_args(argv)

    m, site, out = Path(a.matte), Path(a.site), Path(a.out)
    if out.suffix.lower() != ".mov":
        print("--out precisa terminar em .mov (áudio PCM sem atraso de codificador)")
        return 2
    if not (0 < a.alpha_lo < a.alpha_hi <= 255) or a.feather < 1 or a.scale <= 0:
        print("--alpha-lo < --alpha-hi (0-255), --feather >= 1 e --scale > 0")
        return 2
    if out.exists() and not a.overwrite:
        print(f"já existe: {out}")
        return 2
    inputs = [site, m / "matte.json", m / "fgr.mp4", m / "pha.mp4"]
    try:
        if a.wait > 0:
            wait_ready(inputs, a.wait)
    except TimeoutError as e:
        print(e)
        return 3
    missing = [str(p) for p in inputs if not is_ready(p)]
    if missing:
        print("entrada ausente ou em gravação: " + ", ".join(missing))
        return 1
    info = json.loads((m / "matte.json").read_text(encoding="utf-8"))
    out.parent.mkdir(parents=True, exist_ok=True)
    n = int(info["frames"])
    t = n / 30.0
    sd = dur(site)
    if sd < t - 1.5 / 30:
        print(f"site curto: {sd:.3f}s para um trecho de {t:.3f}s")
        return 1
    tmp = part_of(out)
    # the old marker goes first, so nobody pairs it with the plate being written
    out.with_suffix(".json").unlink(missing_ok=True)
    fc = plate_filter(n, a.scale, a.x, a.y, a.feather, a.alpha_lo, a.alpha_hi)
    cmd = ["ffmpeg", "-v", "error", "-y",
           "-i", str(site), "-i", str(m / "fgr.mp4"), "-i", str(m / "pha.mp4"),
           "-f", "lavfi", "-i", "color=c=white:s=1080x1920:r=30",
           "-ss", f"{info['start']:.3f}", "-t", f"{t:.3f}", "-i", info["source"],
           "-filter_complex", fc, "-map", "[v]", "-map", "4:a:0", "-frames:v", str(n),
           "-c:v", "libx264", "-preset", "medium", "-crf", "14", "-r", "30",
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
           "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", "-shortest", "-f", "mov", str(tmp)]
    try:
        subprocess.run(cmd, check=True)
        os.replace(tmp, out)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    scroll = site.with_name(site.name[:-len(site.suffix)] + ".scroll.json") if site.suffix else None
    write_json(out.with_suffix(".json"), {
        "plate": str(out.resolve()), "site": str(site.resolve()),
        "siteScroll": str(scroll.resolve()) if scroll and scroll.is_file() else None,
        "matte": str(m.resolve()), "source": info["source"], "sourceStart": info["start"],
        "sourceEnd": info["end"], "frames": n, "duration": round(t, 3),
        "face": {"scale": a.scale, "x": a.x, "y": a.y, "feather": a.feather,
                 "alphaLo": a.alpha_lo, "alphaHi": a.alpha_hi}}, indent=1)
    print(f"ok: {out} ({n} quadros, {t:.2f}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
