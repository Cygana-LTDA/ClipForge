"""The compose stage: final picture, delivered MP4, stems and cover, moved into place only when all of them are good."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import ad_delivery
import ad_files
import ad_sound
import ad_timing
import adlib
import final_video
import scheduler
import ui_frames
from build_cache import StageReceipt, other_code
from media import media_tools
from media.keys import file_stamp, input_key, tool_stamp


def compose_receipt(ed: adlib.Edit, work: Path, timing: dict, plan: list[dict] | None) -> StageReceipt:
    """Receipt of stems/video.mp4. Block mode (`plan`): the key is the list of block keys, each one
    exactly what its frames depend on; single pass: base.mp4 and the UI PNGs by file stamp."""
    code = other_code(final_video.code_picture(), final_video.PICTURE_OF_ALWAYS)
    if plan is not None:
        key = input_key("compose-blocks-v1", tool_stamp("ffmpeg"), ed.fps, ed.total_frames, final_video.BT709_BSF,
                        [b["key"] for b in plan], *code)
    else:
        key = input_key("compose-v1", tool_stamp("ffmpeg"), ed.fps, ed.total_frames, timing["glitch"],
                        final_video.X264_FINAL, final_video.BT709_BSF, file_stamp(work / "base.mp4"),
                        [file_stamp(p) for p in sorted((work / "ov").glob("o_*.png"))],
                        *filter(None, [adlib.overlay_color(ed)]),      # absent: the key of before the field
                        *code)
    return StageReceipt(work, "compose", key, [work / "stems" / "video.mp4"])


def stage_compose(ed: adlib.Edit, work: Path, overwrite: bool, output: str | None = None, cover_output: str | None = None,
                  *, cache: Path | None = None, blocks: bool = False):
    d = ed.data
    out, cpath = ad_delivery.output_paths(ed, output, cover_output)
    if out.exists() and not overwrite:
        raise FileExistsError(f"{out} exists; deliveries are numbered, pick a new name or pass --overwrite")
    out.parent.mkdir(parents=True, exist_ok=True)
    t = ad_timing.load_timing(ed, work)
    # Item 5: the picture is encoded once into stems/video.mp4; the delivery is only a remux of it
    # with mix.wav, so music.py can swap the audio without touching frames.
    ov_dir = work / "ov"
    # Both files are built under temp names next to their destinations and validated first: stems/
    # (video.mp4 + stems.json) and the delivery are only replaced when everything succeeded, so a
    # failure leaves the previous render consistent (music.py remuxes from stems/video.mp4). The
    # temp names change nothing in the bytes: the MP4 muxer does not store the file name.
    stems_video = work / "stems" / "video.mp4"
    base = work / "base.mp4"
    plan = final_video.compose_block_plan(ed, work, t, cache) if blocks else None
    receipt = compose_receipt(ed, work, t, plan)
    reuse_video = receipt.matches()
    tmp_video = None if reuse_video else ad_files.temp_sibling(stems_video)
    tmp_out = ad_files.temp_sibling(out)
    try:
        if reuse_video:
            n = ed.total_frames  # The receipt is only written after the frame count is confirmed.
            media_tools.log("compose: imagem final reaproveitada, apenas remux")
            scheduler.note_reused()
        elif plan is not None:
            n = final_video.encode_blocks(ed, work, plan, tmp_video)
        else:
            media_tools.log("compose: codificando imagem final")
            ov = ui_frames.normalize_overlay_frames(ov_dir, work / "ov_rgba")
            final_video.encode_video(base, ov, ed.fps, t["glitch"], tmp_video, color=adlib.overlay_color(ed))
            n = ad_files.count_frames(tmp_video)
        if n != ed.total_frames:
            raise RuntimeError(f"stems/video.mp4 has {n} frames, expected {ed.total_frames}")
        ad_delivery.mux_delivery(stems_video if reuse_video else tmp_video, work / "mix.wav", tmp_out)
        m = ad_files.count_frames(tmp_out)
        if m != n:
            raise RuntimeError(f"{out.name}: {m} frames after muxing, the stems video has {n}")
        # Delivery first: on Windows a player holding the old MP4 makes os.replace fail, and that
        # must happen before stems/ moves on.
        os.replace(tmp_out, out)
        if tmp_video is not None:
            os.replace(tmp_video, stems_video)
            receipt.save()
    finally:
        tmp_out.unlink(missing_ok=True)
        if tmp_video is not None:
            tmp_video.unlink(missing_ok=True)
            tmp_video.with_name(tmp_video.stem + "_untagged.mp4").unlink(missing_ok=True)
    ad_delivery.write_stems_manifest(work, fps=ed.fps, frames=ed.total_frames, total=ed.total, mix=ad_sound.mix_settings(d), output=out)
    if cpath:
        if not cpath.exists() or overwrite:
            cpath.parent.mkdir(parents=True, exist_ok=True)
            frame = int(round(adlib.resolve(ed, d["cover"]["at"]) * ed.fps))
            media_tools.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-vf", f"select=eq(n\\,{frame})", "-frames:v", "1", str(cpath)])
        else:
            media_tools.log(f"cover {cpath} exists; kept (pass --overwrite to replace it)")
    media_tools.log(f"wrote {out}")
