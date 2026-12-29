"""The final picture: base + glitch windows + UI layer in stems/video.mp4, in one pass or by cached blocks."""
import math
import os
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import adlib
import cached_blocks
import scheduler
import ui_frames
from build_cache import code_digest, other_code
from media import media_tools
from media.keys import input_key, tool_stamp

# Delivery video encode. stems/video.mp4 is encoded once with these options; every delivered MP4
# (with or without music) is a remux of it, so changing them changes every future delivery.
X264_FINAL = ["-c:v", "libx264", "-profile:v", "high", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p"]
# the x264 options alone left primaries "unknown"; tag BT.709 in the bitstream instead
BT709_BSF = "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1"
TAGS = ["-bsf:v", BT709_BSF, "-movflags", "+faststart"]


def compose_graph(glitch: str, color: str | None, head: str = "") -> str:
    """The one graph that puts the UI layer ([1]) over the plate ([0]), for the single pass, the range preview and the
    blocks. `head`: filters of the plate before the glitch; `glitch`: when it is on. `color` (overlay.color) None keeps the
    text, and so the bytes and the cache keys, of every video made before the field. With "bt709" the plate, whose matrix is
    untagged, is declared BT.709 on the way into RGB and everything comes back with the same matrix: the plate keeps its
    values and the UI plays in the colours it was written with."""
    tag, back = "", ""
    if color == "bt709":
        tag = "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709,"
        back = "scale=out_color_matrix=bt709:out_range=tv,"
    return (f"[0]{head}{tag}rgbashift=rh=-14:bh=14:rv=4:enable='{glitch}',noise=alls=18:allf=t:enable='{glitch}'[b];"
            f"[b][1]overlay=format=auto:eof_action=pass,{back}format=yuv420p[v]")


def glitch_on(glitch: list) -> str:
    return "+".join(f"between(t,{a},{b})" for a, b in glitch) or "0"


def picture_command(base: Path, ov_dir: Path, fps: int, start_number: int, graph: str, out: Path, frames: int | None = None) -> list[str]:
    """The encode of the final picture: whole, or the `frames` of one block."""
    return ["ffmpeg", "-v", "error", "-y", "-i", str(base), "-framerate", str(fps), "-start_number", str(start_number), "-i", str(ov_dir / "o_%04d.png"),
            "-filter_complex", graph, "-map", "[v]", *(["-frames:v", str(frames)] if frames else []), "-r", str(fps), *X264_FINAL, "-an", str(out)]


def tag_command(src: Path, out: Path) -> list[str]:
    return ["ffmpeg", "-v", "error", "-y", "-i", str(src), "-c", "copy", *TAGS, str(out)]


# The digest of code_picture() when every final picture on disk was made. Like base_stage.FILTERS_OF_ALWAYS: whoever changes the graph or a command
# leaves it as it is.
PICTURE_OF_ALWAYS = "4932d811c8120255e509a672bf0bc8f7768a6a62f3b162c67c2b781c5088604c"


def code_picture() -> str:
    """How the code puts the interface over the base and encodes the final picture, whole and in blocks, as drawn for an invented ad."""
    base, ov, out = Path("<base>"), Path("<ov>"), Path("<out>")
    drawn = [ui_frames.rgba_command(Path("<frame>"), out), tag_command(base, out), cached_blocks.join_line("<block>", 30, 30),
             cached_blocks.join_command(Path("<list>"), TAGS, out)]
    for color in (None, "bt709"):
        drawn += [picture_command(base, ov, 30, 0, compose_graph(glitch_on([[1.0, 1.5], [2.0, 2.5]]), color), out),
                  picture_command(base, ov, 30, 5, compose_block_filter(0, 30, [3, 4, 9], color), out, 30)]
    return code_digest(drawn)


def encode_video(base: Path, ov_dir: Path, fps: int, glitch: list, out: Path, start_number: int = 0,
                 color: str | None = None) -> Path:
    """base plate + glitch windows + UI layer -> H.264 video WITHOUT audio, BT.709 tagged.
    `ov_dir` must hold a single-format sequence (see normalize_overlay_frames). `start_number` is
    the first o_NNNN.png (the range preview keeps the absolute frame numbers of the full video;
    `glitch` is then in seconds from that frame)."""
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.stem + "_untagged.mp4")
    media_tools.run(picture_command(base, ov_dir, fps, start_number, compose_graph(glitch_on(glitch), color), tmp))
    media_tools.run(tag_command(tmp, out))
    tmp.unlink()
    return out


def glitch_frames(windows: list, fps: int, total: int) -> set[int]:
    """Output frames inside the glitch windows: encode_video's between(t, a, b), both ends included."""
    out = set()
    for a, b in windows:
        lo, hi = max(0, math.ceil(a * fps - 1e-6)), min(total - 1, math.floor(b * fps + 1e-6))
        out.update(range(lo, hi + 1))
    return out


def _frame_ranges(frames: list[int]) -> list[tuple[int, int]]:
    ranges = []
    for f in sorted(frames):
        if ranges and f == ranges[-1][1] + 1:
            ranges[-1] = (ranges[-1][0], f)
        else:
            ranges.append((f, f))
    return ranges


def compose_block_filter(lo: int, hi: int, glitched: list[int], color: str | None = None) -> str:
    """encode_video's graph for frames [lo, hi) of one base block. The glitch is enabled by the
    block-local frame number `n` instead of the time: exact, and the same for a block wherever it
    lands in the timeline."""
    gl = "+".join(f"between(n,{a},{b})" for a, b in _frame_ranges(glitched)) or "0"
    return compose_graph(gl, color, f"trim=start_frame={lo}:end_frame={hi},setpts=PTS-STARTPTS,")


def compose_block_plan(ed: adlib.Edit, work: Path, timing: dict, cache: Path | None) -> list[dict] | None:
    """The compose blocks with their keys, or None (and a log line) when base.mp4 was not built by
    blocks for this timeline: compose then falls back to the single pass."""
    segments = cached_blocks.load_base_blocks(ed, work)
    if segments is None:
        media_tools.log("compose: base.mp4 não foi montada por blocos para esta edição; codificação única "
                        "(rode --stages base --blocks para compor por blocos)")
        return None
    ov = work / "ov"
    names = [ov / f"o_{i:04d}.png" for i in range(ed.total_frames)]
    missing = [p.name for p in names if not p.is_file()]
    if missing:
        raise FileNotFoundError(f"{ov}: {len(missing)} UI frame(s) missing ({missing[0]}...); run the frames stage")
    with ThreadPoolExecutor(max_workers=8) as pool:
        digests = list(pool.map(cached_blocks.file_digest, names))
    return compose_blocks(ed, segments, digests, timing, cached_blocks.blocks_folder(work, cache))


def compose_blocks(ed: adlib.Edit, segments: list[dict], digests: list[str] | None, timing: dict,
                   folder: Path) -> list[dict]:
    """The compose blocks of the base `segments` with their keys and files. build.py --plan passes
    segments whose base block key is still unknown (key None) or no UI digests (None): those
    blocks come back with key and file None."""
    glitched = glitch_frames(timing["glitch"], ed.fps, ed.total_frames)
    cap = max(1, cached_blocks.BLOCK_SECONDS * ed.fps)
    code = other_code(code_picture(), PICTURE_OF_ALWAYS)
    plan = []
    for s in segments:
        parts = range(0, s["frames"], cap)
        for j, lo in enumerate(parts):
            hi = min(s["frames"], lo + cap)
            f0, f1 = s["start"] + lo, s["start"] + hi
            filt = compose_block_filter(lo, hi, [f - f0 for f in range(f0, f1) if f in glitched], adlib.overlay_color(ed))
            key = None
            if s["key"] is not None and digests is not None:
                key = input_key("compose-block-v1", tool_stamp("ffmpeg"), ed.fps, X264_FINAL, filt, s["key"], digests[f0:f1], *code)
            plan.append({"label": s["segment"] + (f".{j + 1}" if len(parts) > 1 else ""), "f0": f0, "f1": f1,
                         "base": Path(s["file"]) if s.get("file") else None, "filter": filt, "key": key,
                         "file": folder / f"video-{key}.mp4" if key else None})
    return plan


def _block_overlay(ov: Path, f0: int, f1: int, dest: Path) -> None:
    """o_<f0>..o_<f1-1>.png as 8-bit RGBA in `dest` (normalize_overlay_frames, per block)."""
    dest.mkdir(parents=True)
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda i: ui_frames.frame_to_rgba(ov / f"o_{i:04d}.png", dest / f"o_{i:04d}.png"), range(f0, f1)))


def encode_blocks(ed: adlib.Edit, work: Path, plan: list[dict], out: Path) -> int:
    """stems video from the compose blocks: missing blocks are encoded and cached, then all are
    joined by stream copy into `out` with the BT.709 tags and faststart. Returns the frame count."""
    started = time.perf_counter()
    metas, reused, encoded = [], [], []
    for b in plan:
        n = b["f1"] - b["f0"]
        meta = cached_blocks.cached_block(b["file"], n)
        if meta is not None:
            reused.append(b["label"])
            metas.append(meta)
            continue
        t0 = time.perf_counter()
        frames_dir = b["file"].with_name(f".{b['file'].stem}-{os.getpid()}.frames")
        shutil.rmtree(frames_dir, ignore_errors=True)
        try:
            _block_overlay(work / "ov", b["f0"], b["f1"], frames_dir)
            meta = cached_blocks.publish_block(b["file"], n, lambda tmp, b=b, n=n, frames_dir=frames_dir: media_tools.run(
                picture_command(b["base"], frames_dir, ed.fps, b["f0"], b["filter"], tmp, n)))
        finally:
            shutil.rmtree(frames_dir, ignore_errors=True)
        metas.append(meta)
        encoded.append(f"{b['label']} (quadros {b['f0']}-{b['f1'] - 1}, {time.perf_counter() - t0:.1f} s)")
        media_tools.log(f"compose: bloco {b['label']} recodificado (quadros {b['f0']}-{b['f1'] - 1}) em {time.perf_counter() - t0:.1f} s")
    t0 = time.perf_counter()
    cached_blocks.join_blocks([b["file"] for b in plan], metas, ed.total_frames, out, TAGS, ed.fps)
    if not encoded:
        scheduler.note_reused()
    media_tools.log(f"compose: {len(plan)} blocos; reaproveitados {len(reused)}: {', '.join(reused) or 'nenhum'}; "
                    f"recodificados {len(encoded)}: {'; '.join(encoded) or 'nenhum'}; junção {time.perf_counter() - t0:.1f} s; "
                    f"total {time.perf_counter() - started:.1f} s")
    return ed.total_frames
