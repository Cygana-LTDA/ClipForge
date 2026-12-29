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
import plate_filters
from build_cache import code_digest
from media import media_tools

RAMP_FPS = 240   # motion-interpolated frames per second a slow-motion ramp picks from
# Part of the key of every ramp plate on disk, and nobody has to change it again: code_ramp() sees the commands, the frames picked and
# the order they go in. v1 plates were assembled with the concat demuxer (`duration 1/fps`, then fps=): the PNGs entered at 25 fps
# and fps= patched them back, repeating one frame and skipping another every ~6 (Cygana 08/12, also the fast end of Pixel R1).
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


def times_command(cut: list[str]) -> list[str]:
    """Only decodes: showinfo says the time of every frame."""
    return ["ffmpeg", "-hide_banner", "-nostats", "-v", "info", *cut, "-vf", "showinfo", "-fps_mode", "passthrough", "-f", "null", "-"]


def picked_filter(keep: list[int], vf: str, fps: int) -> str:
    return adcolor.ready(f"select='{_select_expr(keep)}',{_without_fps(vf, fps)}")


def picked_command(cut: list[str], script: Path, out: Path) -> list[str]:
    return ["ffmpeg", "-v", "error", "-y", *cut, "-/filter:v", str(script), "-fps_mode", "passthrough", str(out)]


def native_command(cut: list[str], vf: str, fps: int, out: Path) -> list[str]:
    return ["ffmpeg", "-hide_banner", "-nostats", "-v", "info", "-y", *cut, "-vf", f"{_without_fps(vf, fps)},showinfo", "-fps_mode", "passthrough", str(out)]


def smooth_command(cut: list[str], vf: str, out: Path) -> list[str]:
    return ["ffmpeg", "-v", "error", "-y", *cut, "-vf", f"{vf},minterpolate=fps={RAMP_FPS}:mi_mode=mci:mc_mode=aobmc:vsbmc=1", str(out)]


def sequence_command(seq: Path, fps: int, frames: int, post_vf: str, dst: Path) -> list[str]:
    return ["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-start_number", "0", "-i", str(seq / "s%05d.png"), "-frames:v", str(frames),
            *(["-vf", f"format=yuv420p,{post_vf}"] if post_vf else []), "-an", *plate_filters.PLATE_X264, str(dst)]


def sparse_picks(times: list[float], frames: list[tuple[float, int]]) -> tuple[list[int], list[int]]:
    """(the numbers of the frames to take out of the recording, and for each output frame which of them it shows). `frames` is (time, number)
    sorted by time."""
    picks = [frames[i][1] for i in nearest_frames(times, [t for t, _ in frames])]
    keep = sorted(set(picks))
    slot = {n: i for i, n in enumerate(keep)}
    return keep, [slot[n] for n in picks]


def smooth_picks(times: list[float], made: int) -> list[int]:
    """Which of the `made` interpolated frames each output frame shows."""
    return [min(made - 1, round(t * RAMP_FPS)) for t in times]


def ordered(picks: list[int], found: list[Path], seq: Path) -> list[tuple[Path, Path]]:
    """(frame, name in the sequence): the sequence is read at the output rate, so output frame n IS picked frame n. The concat demuxer with
    `duration 1/fps` repeated and skipped frames."""
    return [(found[i], seq / f"s{n:05d}.png") for n, i in enumerate(picks)]


def drawn_ramp() -> list:
    """The commands of a picture that changes speed, which frames it picks and the order they go in, for an invented take."""
    cut, vf, out = ["<cut>"], "<before>,fps=30,<after>", Path("<frames>")
    times = [0.0, 0.05, 0.1, 9.0]
    picks = nearest_frames(times, [0.0, 0.04, 0.06, 0.2])
    # the numbers of the recording are out of order, as a file with B-frames may say them
    order = [sparse_picks(times, [(0.0, 0), (0.04, 2), (0.06, 1), (0.2, 3)]), smooth_picks(times, 30),
             [[frame.name, place.name] for frame, place in ordered([0, 2, 2, 1], [Path(f"<{i}>") for i in range(3)], Path("<seq>"))]]
    return [times_command(cut), picked_filter([1, 2, 3, 7], vf, 30), picked_command(cut, Path("<script>"), out), native_command(cut, vf, 30, out),
            smooth_command(cut, vf, out), *[sequence_command(Path("<seq>"), 30, 12, post, Path("<plate>")) for post in ("", "<post>")],
            picks, order, [round(t, 6) for lo, hi, span in ((0.5, 3.0, 0.6), (3.0, 0.5, 0.9), (2.0, 2.0, 0.8)) for t in adlib.ramp_times(12, 30, span, lo, hi)]]


# The digest of code_ramp() when every plate on disk was made. Like base_stage.FILTERS_OF_ALWAYS: whoever changes a command, a
# pick or the order leaves it as it is.
RAMP_OF_ALWAYS = "3e97edeb02d50950af699c3b53b554d78e1987337fd9720492a83a2b7dc06174"


def code_ramp() -> str:
    """How the code changes the speed of a picture, which the key of the plate sees only as RAMP_FPS."""
    return code_digest(drawn_ramp())


def _sparse_native_frames(k: adlib.Take, vf: str, fps: int, times: list[float], cut: list[str],
                          tmp_dir: Path) -> tuple[list[Path], list[int]]:
    """(PNG per distinct picked frame, index into them per output frame) for a native ramp faster
    than RAMP_MAX_SPEED. The passthrough of the <= 4x path writes one 1080x1920 PNG per decoded
    frame: at 8x over a 7.5 s take that is 3600 PNGs (~10 GB) and as many tonemaps. Here a first
    pass only decodes and reads every frame's time (showinfo, no filter: the plate filter without
    fps= keeps the timestamps), the picks are made on those times exactly as in the <= 4x path, and
    a second pass selects just those frames by number before the plate filter. Both passes cut the
    same span with the same options, so `n` of select counts the same frames showinfo listed."""
    r = media_tools.run(times_command(cut))
    # (time, frame number) sorted by time; select's n is showinfo's n (decode output order)
    frames = sorted((float(m.group(2)), int(m.group(1))) for m in _SHOWINFO_PTS.finditer(r.stderr or ""))
    if not frames:
        raise RuntimeError(f"take {k.id}: no frame decoded for the ramp")
    keep, picks = sparse_picks(times, frames)
    # the select list can be thousands of characters: FFmpeg 7+ reads the option from a file (-/opt)
    script = tmp_dir / "select.txt"
    script.write_text(picked_filter(keep, vf, fps), encoding="utf-8")
    media_tools.run(picked_command(cut, script, tmp_dir / "f%05d.png"))
    hi = sorted(tmp_dir.glob("f*.png"))
    if len(hi) != len(keep):
        raise RuntimeError(f"take {k.id}: ffmpeg wrote {len(hi)} ramp frames, {len(keep)} were selected")
    return hi, picks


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
            r = media_tools.run(native_command(cut, vf, ed.fps, tmp_dir / "f%05d.png"))
            hi = sorted(tmp_dir.glob("f*.png"))
            pts = sorted(float(m.group(2)) for m in _SHOWINFO_PTS.finditer(r.stderr or ""))
            if hi and len(pts) != len(hi):
                raise RuntimeError(f"take {k.id}: ffmpeg wrote {len(hi)} ramp frames but reported {len(pts)} times")
            picks = nearest_frames(times, pts)
        else:
            media_tools.run(smooth_command(cut, vf, tmp_dir / "f%05d.png"))
            hi = sorted(tmp_dir.glob("f*.png"))
            picks = smooth_picks(times, len(hi))
        if not hi:
            raise RuntimeError(f"take {k.id}: the ramp produced no frames from {src}")
        # Hard links: a repeated pick costs no copy.
        seq = tmp_dir / "seq"
        seq.mkdir()
        for frame, place in ordered(picks, hi, seq):
            ad_files.link_or_copy(frame, place)
        media_tools.run(sequence_command(seq, ed.fps, frames, post_vf, dst))
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
