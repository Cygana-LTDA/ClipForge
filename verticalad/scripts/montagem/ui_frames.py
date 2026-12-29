"""The frames stage: the UI layer rendered to PNG frames with alpha (renderer/frames.js), all in the same pixel format."""
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import adlib
import module_home
import scheduler
from build_cache import StageReceipt, tree_content
from media import media_tools
from media.keys import content_hash, file_stamp, input_key, tool_stamp


def frames_receipt(ed: adlib.Edit, work: Path, overlay: Path | None = None) -> StageReceipt:
    """Receipt of the full UI render in <work>/ov: valid while the overlay folder, the renderer,
    node and the browser are the ones that produced it. The range preview reads it to reuse frames.
    `overlay`: the overlay folder to key (build.py --plan passes the one its dry run assembled)."""
    renderer = module_home.MODULE_DIR / "renderer"
    frames = [work / "ov" / f"o_{i:04d}.png" for i in range(ed.total_frames)]
    dependencies = work / ".build-cache" / "frame-dependencies.json"
    # Same candidates as frames.js's browserPath(). When that executable changes, its
    # screenshots and font rendering must be regenerated even if the overlay bytes stayed put.
    browsers = [os.environ.get("CHROME_PATH"), "C:/Program Files/Google/Chrome/Application/chrome.exe",
                "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
                "C:/Program Files/Microsoft/Edge/Application/msedge.exe"]
    key = input_key("frames-v1", ed.fps, ed.total_frames, tree_content(overlay or work / "overlay"),
                    [content_hash(renderer / name) for name in ("frames.js", "probe.js", "package-lock.json")],
                    tool_stamp("node"), [file_stamp(Path(path)) if path else None for path in browsers],
                    *adlib.browser_args(ed))
    return StageReceipt(work, "frames", key, [work / "rects.json", work / "frames-sigs.json", dependencies, *frames])


def stage_frames(ed: adlib.Edit, work: Path, workers: int, reuse: Path | None = None):
    """UI frames + rects.json (element boxes per frame: safe zones and rhythm in review.py) +
    frames-sigs.json (what each frame paints). `reuse`: a work folder whose frames with an identical
    signature are copied instead of rendered: the main version's for a hook, or `work` itself with
    --blocks (the previous ov/ stays in place until the new render is complete)."""
    renderer = module_home.MODULE_DIR / "renderer"
    ov = work / "ov"
    dependencies = work / ".build-cache" / "frame-dependencies.json"
    receipt = frames_receipt(ed, work)
    if len(list(ov.glob("o_*.png"))) == ed.total_frames and receipt.matches():
        media_tools.log(f"frames: {ed.total_frames} quadros de interface reaproveitados")
        scheduler.note_reused()
        return
    if not module_home.renderer_ready(renderer):
        raise RuntimeError(module_home.renderer_missing(renderer))
    receipt.invalidate()
    media_tools.log(f"frames: renderizando {ed.total_frames} quadros de interface")
    dependencies.parent.mkdir(parents=True, exist_ok=True)
    dependencies.unlink(missing_ok=True)
    # Render into temp names and publish only a complete render: an interrupted or failed render
    # used to leave a half-filled ov/ that compose or the range preview could pick up. Leftovers of
    # a killed run are ours to remove (the workspace lock is held).
    for stale in [*work.glob(".ov-*.partial"), *work.glob(".ov-*.old")]:
        shutil.rmtree(stale, ignore_errors=True)
    token = f"{os.getpid()}-{time.monotonic_ns()}"
    tmp_ov = work / f".ov-{token}.partial"           # frames.js creates it
    tmp_files = {work / "rects.json": work / f".rects-{token}.partial.json",
                 work / "frames-sigs.json": work / f".frames-sigs-{token}.partial.json",
                 dependencies: dependencies.with_name(f".{dependencies.stem}-{token}.partial.json")}
    cmd = ["node", str(renderer / "frames.js"), str(work / "overlay" / "overlay.html"), str(tmp_ov), "--fps", str(ed.fps),
           "--frames", str(ed.total_frames), "--workers", str(workers),
           "--rects", str(tmp_files[work / "rects.json"]), "--sigs", str(tmp_files[work / "frames-sigs.json"]),
           "--cache-dependencies", str(tmp_files[dependencies]), *adlib.browser_args(ed)]
    if reuse and (reuse / "frames-sigs.json").exists() and (reuse / "ov").is_dir():
        cmd += ["--reuse-from", str(reuse / "ov"), "--reuse-sigs", str(reuse / "frames-sigs.json")]
    try:
        subprocess.run(cmd, check=True)
        n = len(list(tmp_ov.glob("o_*.png")))
        if n != ed.total_frames:
            raise RuntimeError(f"rendered {n} frames, expected {ed.total_frames}")
        empty = [p.name for p in tmp_ov.glob("o_*.png") if p.stat().st_size == 0]
        if empty:
            raise RuntimeError(f"frames.js wrote {len(empty)} empty frame(s) ({empty[0]}...)")
        missing = [p.name for p in tmp_files.values() if not p.is_file()]
        if missing:
            raise RuntimeError(f"frames.js did not write {', '.join(missing)}")
        _swap_folder(tmp_ov, ov)
        for final, tmp in tmp_files.items():
            os.replace(tmp, final)
    finally:
        shutil.rmtree(tmp_ov, ignore_errors=True)
        for tmp in tmp_files.values():
            tmp.unlink(missing_ok=True)
    if json.loads(dependencies.read_text(encoding="utf-8"))["allAssetsTracked"] is True:
        receipt.save()
    else:
        media_tools.log("frames: reuso desativado para ativos fora da pasta overlay")


def _swap_folder(new: Path, dest: Path) -> None:
    """Replace folder `dest` with `new` (same parent). Windows cannot atomically replace a non-empty
    folder, so the old one is first renamed aside; if the second rename fails it is put back. A
    reader holding a file open in `dest` makes the first rename fail, and `dest` stays intact."""
    old = None
    if dest.exists():
        old = dest.with_name(f".{dest.name}-{os.getpid()}-{time.monotonic_ns()}.old")
        try:
            os.replace(dest, old)
        except OSError as e:
            raise RuntimeError(f"{dest} está em uso (feche o programa que lê esses quadros) e não foi trocado: {e}") from e
    try:
        os.replace(new, dest)
    except OSError:
        if old is not None:
            os.replace(old, dest)
        raise
    if old is not None:
        shutil.rmtree(old, ignore_errors=True)


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def png_format(path: Path) -> tuple[int, int]:
    """(bit depth, colour type) from the IHDR chunk, which the PNG spec requires to come first:
    bytes 24 and 25 of the file. Colour type 2 = RGB, 6 = RGBA."""
    with open(path, "rb") as f:
        head = f.read(26)
    if len(head) < 26 or head[:8] != PNG_SIGNATURE or head[12:16] != b"IHDR":
        raise ValueError(f"{path} is not a PNG with a leading IHDR chunk")
    return head[24], head[25]


def rgba_command(src: Path, dst: Path) -> list[str]:
    return ["ffmpeg", "-v", "error", "-y", "-i", str(src), "-pix_fmt", "rgba", str(dst)]


def frame_to_rgba(src: Path, dst: Path) -> None:
    if png_format(src) == (8, 6):
        try:
            os.link(src, dst)          # unchanged frame: a hard link avoids copying ~700 PNGs
        except OSError:
            shutil.copy2(src, dst)
    else:
        media_tools.run(rgba_command(src, dst))


def normalize_overlay_frames(ov: Path, dest: Path, workers: int = 8) -> Path:
    """Return a folder whose o_NNNN.png frames are all 8-bit RGBA.

    Chrome writes fully opaque screenshots (intro, end card) as rgb24 PNGs and the rest as rgba. The
    image2 demuxer then changes pixel format mid-sequence, FFmpeg re-initialises the filtergraph and
    the overlay restarts: one black frame where the format flips (Shiva Labs, frame 630, start of the
    end card) and the UI layer one frame late from the intro on. A single pixel format avoids the
    reinit. The renderer's folder `ov` is never modified: a mixed sequence is rebuilt in `dest`
    (rgba frames hard-linked, the others converted losslessly); a uniform rgba sequence is used as is.
    """
    frames = sorted(ov.glob("o_*.png"))
    if not frames:
        raise FileNotFoundError(f"no o_*.png frames in {ov}")
    if all(png_format(f) == (8, 6) for f in frames):
        return ov
    if dest.exists():
        shutil.rmtree(dest)        # dest is a derived folder owned by this function, never `ov`
    dest.mkdir(parents=True)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(lambda f: frame_to_rgba(f, dest / f.name), frames))
    media_tools.log(f"overlay frames normalized to rgba in {dest}")
    return dest
