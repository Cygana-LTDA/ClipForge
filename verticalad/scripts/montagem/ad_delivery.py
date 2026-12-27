"""The delivered files: where they go, the remux of the final picture with the mix, and the stems manifest."""
import json
import os
import sys
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import ad_files
import ad_sound
import adlib
import media_tools

STEMS_SCHEMA = "clipforge.vertical-ad-stems"


def old_delivery(ed: adlib.Edit, p: str) -> Path | None:
    """The file a relative `output` / `cover.output` names from the repository root, where these paths
    started until 2026-12-24, when it exists and is not the file the path names today."""
    old = ad_files.REPO / p
    if Path(p).is_absolute() or not old.is_file() or old.resolve() == ed.rel(p).resolve():
        return None
    return old


def delivered_path(ed: adlib.Edit) -> Path:
    """The MP4 this edit already delivered, to be read: at its place, or at the old one when only that
    exists (a video built before the change)."""
    p = ed.data["output"]
    q = Path(p)
    if q.is_absolute():
        return q
    return ed.rel(p) if ed.rel(p).is_file() else old_delivery(ed, p) or ed.rel(p)


def old_delivery_warnings(ed: adlib.Edit, output: str | None = None, cover_output: str | None = None) -> list[str]:
    """What to say before a build whose edit.json already delivered to the old place. Nothing is moved,
    deleted or replaced there; the paths of the command line never changed meaning."""
    cover = (ed.data.get("cover") or {}).get("output")
    asked = [("output", ed.data["output"], output), ("cover.output", cover, cover_output)]
    return [f"{field} relativo agora parte da pasta do edit.json: vai para {ed.rel(p).resolve()}. Já existe um arquivo no "
            f"lugar antigo, {old.resolve()}, e ele fica como está"
            for field, p, override in asked if p and not override and (old := old_delivery(ed, p))]


def mux_delivery(video: Path, mix: Path, out: Path) -> Path:
    """Delivered MP4 = the stems video copied as is + the mix as AAC 256k/48 kHz. No frame is
    re-encoded, so a new mix (music.py) cannot shift or alter the picture. The audio is padded or
    cut to the exact length of the picture: a mix a few samples short of it (ed.total rounded to 4
    decimals, e.g. 1153 frames = 38.43333 s -> 38.4333 s) made -shortest drop the last 2 frames, and
    an endless apad under -shortest left the last AAC packets to the muxer's timing."""
    out.parent.mkdir(parents=True, exist_ok=True)
    v = next(s for s in media_tools.ffprobe_json(str(video))["streams"] if s.get("codec_type") == "video")
    samples = round(float(Fraction(int(v["duration_ts"])) * Fraction(v["time_base"]) * 48000))
    media_tools.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-i", str(mix), "-map", "0:v", "-map", "1:a",
                     "-c:v", "copy", "-af", f"aresample=48000,{ad_sound.fixed_length(samples)}", "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
                     "-movflags", "+faststart", str(out)])
    return out


def write_stems_manifest(work: Path, *, fps: int, frames: int, total: float, mix: dict, output: Path,
                         video: str = "stems/video.mp4", voice: str = "voice.wav", sfx: str = "sfx.wav") -> Path:
    """Write <work>/stems/stems.json (clipforge.vertical-ad-stems v1). Paths other than `output` are
    relative to the work folder. Written to a temp file and replaced so a reader (the app) never
    sees a half-written manifest."""
    doc = {"schema": STEMS_SCHEMA, "version": 1, "video": video, "voice": voice, "sfx": sfx,
           "fps": int(fps), "frames": int(frames), "total": round(float(total), 4),
           "mix": {k: mix[k] for k in ad_sound.MIX_DEFAULTS}, "output": str(Path(output).resolve()),
           "createdAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    path = work / "stems" / "stems.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return path


def output_paths(ed: adlib.Edit, output: str | None = None, cover_output: str | None = None) -> tuple[Path, Path | None]:
    """Delivery and cover paths: CLI overrides (relative to the current directory) win over
    edit.json (relative to its own folder). The regression renders elsewhere this way without
    editing the approved edit.json."""
    d = ed.data
    out = Path(output).resolve() if output else ed.rel(d["output"]).resolve()
    cover = d.get("cover")
    if cover_output:
        if not cover or "at" not in cover:
            raise ValueError("--cover-output needs cover.at in edit.json")
        return out, Path(cover_output).resolve()
    return out, (ed.rel(cover["output"]).resolve() if cover else None)
