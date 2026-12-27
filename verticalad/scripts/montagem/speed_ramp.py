"""Plates whose picture changes speed (takes[].picture.speed): native frames picked by time, or interpolated ones."""
import bisect
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import ad_files
import adcolor
import adlib
import media_tools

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
    r = media_tools.run(["ffmpeg", "-hide_banner", "-nostats", "-v", "info", *cut, "-vf", "showinfo",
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
    media_tools.run(["ffmpeg", "-v", "error", "-y", *cut, "-/filter:v", str(script), "-fps_mode", "passthrough",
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
    media_tools.log(f"take {k.id}: " + (f"velocidade constante {ramp['from']:g}x, " if ramp["from"] == ramp["to"] else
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
            r = media_tools.run(["ffmpeg", "-hide_banner", "-nostats", "-v", "info", "-y", *cut,
                                 "-vf", f"{_without_fps(vf, ed.fps)},showinfo", "-fps_mode", "passthrough",
                                 str(tmp_dir / "f%05d.png")])
            hi = sorted(tmp_dir.glob("f*.png"))
            pts = sorted(float(m.group(2)) for m in _SHOWINFO_PTS.finditer(r.stderr or ""))
            if hi and len(pts) != len(hi):
                raise RuntimeError(f"take {k.id}: ffmpeg wrote {len(hi)} ramp frames but reported {len(pts)} times")
            picks = nearest_frames(times, pts)
        else:
            media_tools.run(["ffmpeg", "-v", "error", "-y", *cut,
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
            ad_files.link_or_copy(hi[i], seq / f"s{n:05d}.png")
        media_tools.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(ed.fps), "-start_number", "0",
                         "-i", str(seq / "s%05d.png"), "-frames:v", str(frames),
                         *(["-vf", f"format=yuv420p,{post_vf}"] if post_vf else []), "-an", "-c:v", "libx264",
                         "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p", str(dst)])
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
