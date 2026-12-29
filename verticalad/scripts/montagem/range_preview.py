"""build.py --range A:B: only that interval of the ad, in <work>/preview/, never the delivery."""
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import ad_delivery
import ad_files
import ad_timing
import adlib
import cached_blocks
import final_video
import module_home
import plate_filters
import reuse_report
import take_plates
import ui_frames
from media import media_tools

# Pixel 07/12: each opening test (slow motion, freeze, ramp) cost a full 5-6 min render, and the
# fast tests were hand-made FFmpeg cuts without UI or captions. --range renders only an interval of
# the OUTPUT timeline with the real plates (picture freeze and ramp included), the UI layer with
# captions and the mixed audio, into <work>/preview/range-<a>-<b>.mp4. It never writes the edit's
# output, base.mp4, ov/ or stems/, and it reuses every cache: the plate cache, the full UI render
# when its receipt still matches, and the audio stage (whose mix needs the whole timeline anyway:
# loudnorm and ducking are measured over the full video, so the range plays at delivery level).

PREVIEW_DIR = "preview"


def range_bound(ed: adlib.Edit, text: str) -> float:
    """A range bound: seconds of the output (`5`, `2.5`) or any edit anchor (`R2+1.0`, `R1:recado`,
    `end`, `total`). Anchors on words need the words stage (timing.js)."""
    text = text.strip()
    if not text:
        raise ValueError("empty bound")
    try:
        value = float(text)
    except ValueError:
        return adlib.resolve(ed, text)
    if not math.isfinite(value):
        raise ValueError(f"{text} is not a time")
    return value


def parse_range(ed: adlib.Edit, spec: str) -> tuple[float, float]:
    """`A:B` or `A..B` -> (a, b) in output seconds. Anchors contain ':' too (`R1:recado`), so every
    ':' is tried as the separator and exactly one split must give two valid bounds; `..` is never
    part of an anchor and can be used when a split is ambiguous."""
    if ".." in spec:
        splits = [tuple(spec.split("..", 1))]
    else:
        splits = [(spec[:i], spec[i + 1:]) for i, c in enumerate(spec) if c == ":"]
    if not splits:
        raise ValueError(f"--range {spec!r}: write A:B (seconds or anchors, e.g. 0:5 or R1:R2+1.0)")
    found, errors = [], []
    for a, b in splits:
        try:
            found.append((range_bound(ed, a), range_bound(ed, b)))
        except (KeyError, ValueError, IndexError) as e:
            errors.append(f"{a!r} : {b!r} -> {e}")
    if not found:
        raise ValueError(f"--range {spec!r}: no reading gives two valid bounds ({'; '.join(errors)})")
    if len(set(found)) > 1:
        raise ValueError(f"--range {spec!r} is ambiguous; separate the bounds with '..' (e.g. R1:recado..R2)")
    a, b = found[0]
    if b <= a:
        raise ValueError(f"--range {spec!r}: the end ({b:.3f} s) must be after the start ({a:.3f} s)")
    return a, b


def range_frames(ed: adlib.Edit, a: float, b: float) -> tuple[int, int]:
    """[f0, f1) output frames of the range, rounded to the nearest frame and clipped to the video."""
    f0 = max(0, int(round(a * ed.fps)))
    f1 = min(ed.total_frames, int(round(b * ed.fps)))
    if f0 >= ed.total_frames:
        raise ValueError(f"--range starts at {a:.3f} s, after the end of the video ({ed.total:.3f} s)")
    if f1 <= f0:
        raise ValueError(f"--range {a:.3f}-{b:.3f} s is shorter than one frame")
    if b * ed.fps > ed.total_frames + 0.5:
        media_tools.log(f"! --range: end {b:.3f} s clipped to the video end {ed.total:.3f} s")
    return f0, f1


def range_base(ed: adlib.Edit, work: Path, cache: Path | None, f0: int, f1: int, folder: Path) -> Path:
    """Base plate of frames [f0, f1): only the plates of the takes the range touches are built (from
    the plate cache when present), trimmed and concatenated like stage_base does."""
    touched = [(seg, start, n) for seg, start, n in cached_blocks.base_segments(ed) if n > 0 and start < f1 and start + n > f0]
    plates = {seg: folder / f"v_{ed.takes[seg].id}.mp4" for seg, _, _ in touched if isinstance(seg, int)}
    with reuse_report.reuse_scope(work, "rangePlates", media_tools.log):
        take_plates.build_plates(ed, work, cache, plates)
    inputs, filt = [], []
    for j, (seg, start, n) in enumerate(touched):
        lo, hi = max(f0, start) - start, min(f1, start + n) - start
        if isinstance(seg, int):
            inputs += ["-i", str(plates[seg])]
            filt.append(f"[{j}]{plate_filters.plate_join(ed)},trim=start_frame={lo}:end_frame={hi},setpts=PTS-STARTPTS[s{j}]")
        else:
            inputs += ["-f", "lavfi", "-i", f"color=c=black:s=1080x1920:r={ed.fps}:d={(hi - lo) / ed.fps + 1}"]
            filt.append(f"[{j}]format=yuv420p,setsar=1,trim=end_frame={hi - lo}[s{j}]")
    filt.append("".join(f"[s{j}]" for j in range(len(touched))) + f"concat=n={len(touched)}:v=1:a=0,fps={ed.fps}[v]")
    out = folder / "base.mp4"
    media_tools.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(filt), "-map", "[v]",
                     "-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p", str(out)])
    n = ad_files.count_frames(out)
    if n != f1 - f0:
        raise RuntimeError(f"range base has {n} frames, expected {f1 - f0}")
    return out


def range_ui_frames(ed: adlib.Edit, work: Path, workers: int, f0: int, f1: int, folder: Path) -> Path:
    """UI frames o_<f0>..o_<f1-1>.png (absolute numbers) in folder/ov: hard links to the full render
    when its receipt still matches the overlay, else rendered by frames.js for the range only."""
    ov = folder / "ov"
    ov.mkdir(parents=True, exist_ok=True)
    names = [f"o_{i:04d}.png" for i in range(f0, f1)]
    full = work / "ov"
    if len(list(full.glob("o_*.png"))) == ed.total_frames and ui_frames.frames_receipt(ed, work).matches():
        for name in names:
            ad_files.link_or_copy(full / name, ov / name)
        media_tools.log(f"range: {len(names)} quadros de interface reaproveitados do render completo")
        return ov
    renderer = module_home.MODULE_DIR / "renderer"
    if not module_home.renderer_ready(renderer):
        raise RuntimeError(module_home.renderer_missing(renderer))
    media_tools.log(f"range: renderizando {len(names)} quadros de interface")
    subprocess.run(["node", str(renderer / "frames.js"), str(work / "overlay" / "overlay.html"), str(ov),
                    "--fps", str(ed.fps), "--from", str(f0), "--to", str(f1 - 1),
                    "--workers", str(max(1, min(workers, len(names)))), *adlib.browser_args(ed)], check=True)
    missing = [name for name in names if not (ov / name).is_file()]
    if missing:
        raise RuntimeError(f"range: frames.js did not write {len(missing)} frames ({missing[0]}...)")
    return ov


def render_range(ed: adlib.Edit, work: Path, cache: Path | None, spec: str, workers: int) -> Path:
    """<work>/preview/range-<a>-<b>.mp4 for --range `spec` (see the section comment above)."""
    t = ad_timing.load_timing(ed, work)                 # words for anchors, glitch windows for the compose
    a, b = parse_range(ed, spec)
    f0, f1 = range_frames(ed, a, b)
    mix = work / "mix.wav"
    if not mix.is_file():
        raise FileNotFoundError(f"{mix} not found: run the audio stage before --range")
    name = f"range-{f0 / ed.fps:.2f}-{f1 / ed.fps:.2f}"
    preview = work / PREVIEW_DIR
    folder = preview / f".{name}.tmp"
    if folder.exists():
        shutil.rmtree(folder)                 # a previous interrupted preview of the same range
    folder.mkdir(parents=True)
    out = preview / f"{name}.mp4"
    tmp_out = ad_files.temp_sibling(out)
    try:
        media_tools.log(f"range: quadros {f0}-{f1 - 1} ({f0 / ed.fps:.3f}-{f1 / ed.fps:.3f} s) de {ed.total_frames}")
        base = range_base(ed, work, cache, f0, f1, folder)
        ov = ui_frames.normalize_overlay_frames(range_ui_frames(ed, work, workers, f0, f1, folder), folder / "ov_rgba")
        t0 = f0 / ed.fps
        glitch = [[round(x - t0, 4), round(y - t0, 4)] for x, y in t["glitch"] if y > t0 and x < f1 / ed.fps]
        video = final_video.encode_video(base, ov, ed.fps, glitch, folder / "video.mp4", start_number=f0, color=adlib.overlay_color(ed))
        wav = folder / "mix.wav"
        media_tools.run(["ffmpeg", "-v", "error", "-y", "-i", str(mix), "-af",
                         f"atrim=start={t0:.6f}:end={f1 / ed.fps:.6f},asetpts=PTS-STARTPTS", "-c:a", "pcm_s16le", str(wav)])
        ad_delivery.mux_delivery(video, wav, tmp_out)
        n = ad_files.count_frames(tmp_out)
        if n != f1 - f0:
            raise RuntimeError(f"{out.name}: {n} frames, expected {f1 - f0}")
        os.replace(tmp_out, out)              # a preview of the same range is replaced on purpose
    finally:
        tmp_out.unlink(missing_ok=True)
        shutil.rmtree(folder, ignore_errors=True)
    media_tools.log(f"wrote {out}")
    return out
