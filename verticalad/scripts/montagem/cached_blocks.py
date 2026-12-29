"""Blocks of video kept in <work>/cache/blocks/ and joined by stream copy (build.py --blocks), and the base made of them."""
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import ad_files
import adlib
import plate_filters
import scheduler
from build_cache import code_digest, other_code
from media import media_tools
from media.keys import file_stamp, input_key, tool_stamp
from media.safe_write import write_json

# Block mode (build.py --blocks, or CLIPFORGE_VERTICAL_AD_BLOCKS=1): see BLOCK_SECONDS.
BLOCKS_ENV = "CLIPFORGE_VERTICAL_AD_BLOCKS"
BASE_BLOCKS_MANIFEST = "base-blocks.json"

# Cygana 07-08/12: one plate swap re-encoded the whole base.mp4 (107-250 s) and one caption fix the
# whole stems/video.mp4 (109-199 s). In block mode both are cut at the segments of base_segments()
# (intro black, each take plate, end black), long segments further into BLOCK_SECONDS sub-blocks
# counted from the segment start (so trimming a take's end only touches its last sub-block). Each
# block is an independent encode (it starts on an IDR; x264 GOPs are closed by default), cached in
# <cache>/blocks/ under a key of exactly what its frames depend on, and the full file is the concat
# demuxer's stream copy of the blocks. A block that is reused is copied bit for bit, so the frames
# outside a change are identical to the previous export.
#
# Exactness of the keys:
#   base block    = its source (plate content hash, or "black"), frame count, filter graph, encoder.
#   compose block = its base block key + offset inside it (H.264 decoding is bit exact, and every
#                   base block decodes alone), the content hash of each UI PNG of its range, the
#                   glitch frames inside it (block-local), the filter graph and encoder. A cut that
#                   shifts animations changes the PNGs of the later frames, so those blocks miss.
#
# Block mode is opt-in because its delivered bytes differ from the single pass (other GOP layout):
# approved edits re-rendered without --blocks keep their exact bytes.
BLOCK_SECONDS = 4
# Same encoder as stage_base's single pass, so a block base has the plates' generation count.
BASE_X264 = ["-c:v", "libx264", "-preset", "medium", "-crf", "12", "-pix_fmt", "yuv420p"]
# The concat demuxer copies streams: every block must carry the same SPS/PPS. A plate segment and a
# black segment get different colour VUI from FFmpeg (plate frames are tagged BT.709, the colour
# source is not), so the VUI is rewritten to the one of the single-pass base (range tv, BT.709
# primaries/transfer, matrix unspecified). Only metadata changes; the compose overlay was measured
# to give identical pixels for every range/primaries/transfer tag as long as the matrix stays
# unspecified, which is what the single pass produces.
BASE_VUI_BSF = "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=2:video_full_range_flag=0"


def blocks_default() -> bool:
    """--blocks default: CLIPFORGE_VERTICAL_AD_BLOCKS=1 turns block mode on for a machine."""
    return os.environ.get(BLOCKS_ENV, "").strip().lower() in {"1", "true", "yes", "on"}


def blocks_folder(work: Path, cache: Path | None, create: bool = True) -> Path:
    """<cache>/blocks (shared by the main version and its hooks), or the work folder's own cache."""
    folder = (cache if cache is not None else work / ".build-cache") / "blocks"
    if create:
        folder.mkdir(parents=True, exist_ok=True)
    return folder


def file_digest(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def stream_extradata(path: Path) -> str:
    """Hash of the H.264 SPS/PPS (avcC) of the first video stream."""
    r = media_tools.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=extradata_hash",
                         "-show_data_hash", "sha256", "-of", "csv=p=0", str(path)])
    return r.stdout.strip()


def check_timeline(path: Path, frames: int) -> None:
    """The joined video must have `frames` packets whose presentation times start at 0 and step by
    exactly one frame: a joint that drops, duplicates or shifts a frame would show up here (and as
    audio drift after mux_delivery, which copies the video and pads the audio to it)."""
    r = media_tools.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts",
                         "-of", "csv=p=0", str(path)])
    pts = sorted(int(x) for x in r.stdout.split() if x.strip() and x.strip() != "N/A")
    if len(pts) != frames:
        raise RuntimeError(f"{path.name}: {len(pts)} frames with timestamps, expected {frames}")
    steps = {b - a for a, b in zip(pts, pts[1:])}
    if pts and (pts[0] != 0 or len(steps) > 1):
        raise RuntimeError(f"{path.name}: timestamps not continuous at the block joints "
                           f"(first {pts[0]}, steps {sorted(steps)[:5]})")


def _block_meta(path: Path) -> Path:
    return path.with_suffix(".json")


def cached_block(path: Path, frames: int) -> dict | None:
    """The metadata of a finished block, or None. A block is published as <key>.mp4 and then its
    <key>.json; both must be there and agree, so a crash in between is a miss, never a reuse."""
    try:
        meta = json.loads(_block_meta(path).read_text(encoding="utf-8"))
        size = path.stat().st_size
    except (OSError, UnicodeError, ValueError):
        return None
    if meta.get("frames") != frames or meta.get("bytes") != size or not size or not meta.get("extradata"):
        return None
    return meta


def publish_block(path: Path, frames: int, encode) -> dict:
    """Run `encode(tmp)` into a temp sibling of `path`, validate it (frame count, non-empty, SPS/PPS
    readable) and only then move it into place and write its metadata."""
    tmp = ad_files.temp_sibling(path)
    try:
        encode(tmp)
        got = ad_files.count_frames(tmp)
        if got != frames or not tmp.stat().st_size:
            raise RuntimeError(f"block {path.name}: {got} frames, expected {frames}")
        meta = {"frames": frames, "bytes": tmp.stat().st_size, "extradata": stream_extradata(tmp)}
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    write_json(_block_meta(path), meta)
    return meta


def join_line(file: str, frames: int, fps: int) -> str:
    """One block in the list of the concat demuxer; join_blocks says why it declares its length."""
    return "file '" + file.replace("'", "'\\''") + f"'\nduration {frames / fps:.6f}\n"


def join_command(lst: Path, extra: list[str], out: Path) -> list[str]:
    return ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-map", "0:v", "-c", "copy", *extra, str(out)]


def join_blocks(files: list[Path], metas: list[dict], frames: int, out: Path, extra: list[str], fps: int) -> None:
    """Concat demuxer stream copy of `files` into `out` (a temp path the caller publishes)."""
    extradata = {m["extradata"] for m in metas}
    if len(extradata) != 1:
        # Never happens with identical encoder settings; a stream copy would decode garbage after
        # the first joint, so stop instead of delivering it.
        raise RuntimeError(f"blocks have different SPS/PPS ({len(extradata)} variants): delete {files[0].parent} and build again")
    lst = ad_files.temp_sibling(out.with_suffix(".txt"))
    try:
        # paths are absolute; the concat syntax escapes a quote as '\''. Each block declares its
        # exact length (frames / fps): the demuxer otherwise places the next block at the end of
        # the previous one's last packet, and a plate whose last frame came out a few ticks short
        # (real Pixel ramp R1 and R11: 3.233008 s for 97 frames) shifted every later frame.
        lst.write_text("".join(join_line(f.resolve().as_posix(), m["frames"], fps) for f, m in zip(files, metas)), encoding="utf-8")
        media_tools.run(join_command(lst, extra, out))
    finally:
        lst.unlink(missing_ok=True)
    n = ad_files.count_frames(out)
    if n != frames:
        raise RuntimeError(f"{out.name}: {n} frames after joining the blocks, expected {frames}")
    check_timeline(out, frames)


def segment_label(ed: adlib.Edit, seg) -> str:
    return ed.takes[seg].id if isinstance(seg, int) else {"intro": "abertura", "end": "tela final"}[seg]


def block_graph(ed: adlib.Edit, seg, n: int, plate: Path | None) -> tuple[list[str], str]:
    """(FFmpeg inputs, filter) of one base block."""
    fps = ed.fps
    if isinstance(seg, int):
        inputs = ["-f", "lavfi", "-i", f"color=c=black:s=1080x1920:r={fps}:d=1", "-i", str(plate)]
        filt = (f"[0]format=yuv420p,setsar=1,trim=end_frame=0[s0];[1]{plate_filters.plate_join(ed)}[s1];"
                f"[s0][s1]concat=n=2:v=1:a=0,fps={fps}[v]")
    else:
        inputs = ["-f", "lavfi", "-i", f"color=c=black:s=1080x1920:r={fps}:d={n / fps + 1}"]
        filt = f"[0]format=yuv420p,setsar=1,trim=end_frame={n},fps={fps}[v]"
    return inputs, filt


def block_command(inputs: list[str], filt: str, n: int, out: Path) -> list[str]:
    return ["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", filt, "-map", "[v]", "-frames:v", str(n),
            *BASE_X264, "-bsf:v", BASE_VUI_BSF, "-an", str(out)]


def drawn_blocks() -> list:
    """The commands of a block of a plate and of a black one, for an invented ad."""
    ed = SimpleNamespace(fps=30, data={"grade": "neutral"})
    return [block_command(*block_graph(ed, seg, 30, Path("<plate 0>")), 30, Path("<block>")) for seg in (0, "end")]


# The digest of code_block() when every block on disk was made. Like base_stage.FILTERS_OF_ALWAYS: whoever changes the command leaves it as it is.
BLOCK_OF_ALWAYS = "517abaa58a2155d34c9452129ba8a36273aeba0194e91db02af3c50de347885c"


def code_block() -> str:
    """How the code encodes a block of the base, which the key of the block sees only in part."""
    return code_digest(drawn_blocks())


def base_block(ed: adlib.Edit, seg, n: int, plate: Path | None) -> tuple[list[str], str, str]:
    """(FFmpeg inputs, filter, cache key) of one base block: take plate `plate` (keyed by its bytes)
    for a take segment, colour black for 'intro'/'end'."""
    fps = ed.fps
    inputs, filt = block_graph(ed, seg, n, plate)
    source = ["plate", file_digest(plate)] if isinstance(seg, int) else ["black"]
    return inputs, filt, input_key("base-block-v1", tool_stamp("ffmpeg"), fps, n, filt, BASE_X264, BASE_VUI_BSF, source,
                                   *other_code(code_block(), BLOCK_OF_ALWAYS))


def base_from_blocks(ed: adlib.Edit, work: Path, cache: Path | None, parts: list[Path], output: Path) -> None:
    """base.mp4 from one cached encode per base segment, joined by stream copy, plus
    <work>/base-blocks.json (segments, keys and files) for compose_block_plan.

    A plate segment is encoded with the single pass's own graph, its concat filter included (fed a
    zero-frame black input): FFmpeg's format negotiation in that filter converts the BT.709-tagged
    plates to the unspecified matrix of the colour source, and a plain re-encode of the plate would
    skip that conversion and change the colours of every take against the single-pass base (plate_join
    says when there is no conversion to keep)."""
    folder = blocks_folder(work, cache)
    started = time.perf_counter()
    segments, metas, reused, encoded = [], [], [], []
    for seg, start, n in base_segments(ed):
        if n == 0:
            continue                       # intro fully covered by the lead of the first plate
        label = segment_label(ed, seg)
        inputs, filt, key = base_block(ed, seg, n, parts[seg] if isinstance(seg, int) else None)
        path = folder / f"base-{key}.mp4"
        meta = cached_block(path, n)
        if meta is None:
            t0 = time.perf_counter()
            meta = publish_block(path, n, lambda tmp, inputs=inputs, filt=filt, n=n: media_tools.run(block_command(inputs, filt, n, tmp)))
            encoded.append(f"{label} ({n} quadros, {time.perf_counter() - t0:.1f} s)")
        else:
            reused.append(label)
        segments.append({"segment": label, "start": start, "frames": n, "key": key, "file": str(path)})
        metas.append(meta)
    target = ad_files.temp_sibling(output)
    t0 = time.perf_counter()
    try:
        join_blocks([Path(s["file"]) for s in segments], metas, ed.total_frames, target, [], ed.fps)
        os.replace(target, output)
    finally:
        target.unlink(missing_ok=True)
    write_json(work / BASE_BLOCKS_MANIFEST, {"base": file_stamp(output), "fps": ed.fps, "frames": ed.total_frames,
                                            "segments": segments})
    if not encoded:
        scheduler.note_reused()                      # one block encoded takes what the whole picture would
    media_tools.log(f"base: {len(segments)} blocos; reaproveitados: {', '.join(reused) or 'nenhum'}; "
                    f"recodificados: {'; '.join(encoded) or 'nenhum'}; junção {time.perf_counter() - t0:.1f} s; "
                    f"total {time.perf_counter() - started:.1f} s")
    media_tools.log(f"base.mp4: {ed.total_frames} frames")


def load_base_blocks(ed: adlib.Edit, work: Path) -> list[dict] | None:
    """The segments of the current base.mp4 when it was built by blocks for this edit's timeline,
    else None (single-pass base, base rebuilt since, or segment files gone)."""
    try:
        doc = json.loads((work / BASE_BLOCKS_MANIFEST).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        return None
    if doc.get("base") != file_stamp(work / "base.mp4") or doc.get("fps") != ed.fps or doc.get("frames") != ed.total_frames:
        return None
    expected = [(start, n) for _, start, n in base_segments(ed) if n > 0]
    segments = doc.get("segments") or []
    if [(s.get("start"), s.get("frames")) for s in segments] != expected:
        return None
    if any(cached_block(Path(s["file"]), s["frames"]) is None for s in segments):
        return None
    return segments


def base_segments(ed: adlib.Edit) -> list[tuple[object, int, int]]:
    """The base plate as (segment, first frame, frame count), in the order stage_base concatenates
    them: 'intro' black (minus the lead shown by the first plate), each take index, 'end' black."""
    lead = int(round(ed.lead * ed.fps))
    segs, f = [], 0
    for seg, n in [("intro", ed.intro_frames - lead)] + [(i, k.frames + (lead if i == 0 else 0)) for i, k in enumerate(ed.takes)] \
            + ([("end", ed.end_frames)] if ed.end_frames else []):
        segs.append((seg, f, n))
        f += n
    assert f == ed.total_frames, (f, ed.total_frames)
    return segs
