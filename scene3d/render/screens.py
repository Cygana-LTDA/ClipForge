"""The videos of the live screens (`props[].screen`): their material for the take hash, the PNG
sequence the builder loads (`clipforge.scene3d-screen` v1) and the flash forecast of the N0
(docs/index.html#cenario-3d-tela).

Same shape as the filmed person (scene3d/person/sequence.py): Blender swaps one PNG per frame, because
its own movie texture (`frame_offset`) does not land on the same frame in EEVEE and in Cycles. The
sequence lives in the render cache, `<cache>/screens/<key>/s000000.png ...`, with its manifest:

    {"schema": "clipforge.scene3d-screen", "version": 1, "material": {...}, "width", "height",
     "frames": [{"file": "s000000.png", "sha256": "..."}, ...]}          one entry per room frame

The take hash carries the SHA-256 of the VIDEO and the interval, not of the PNGs: the PNG bytes change
with the FFmpeg version, and an approval must not fall because FFmpeg was updated. The PNGs are
checked one by one by the builder against the manifest, and the manifest by the render input.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import uuid
from pathlib import Path

from scene3d.library.fetch import sha256_file
from scene3d.validate import registry as R
from scene3d.validate.issues import canonical_json
from scene3d.validate.screen import frame_size, screens_of

from .tools import cache_root, ffmpeg_path

SCHEMA = "clipforge.scene3d-screen"
VERSION = 1
KEY_SCHEMA = "scene3d-screen-seq/1"


class ScreenError(ValueError):
    pass


def video_path(document: Path, screen: dict) -> Path:
    return (Path(document).resolve().parent / screen["video"]).resolve()


def materials(scene, document: Path) -> dict[str, list[tuple[dict, Path]]]:
    """{room id: [(material, video)]}: what each live screen of the scene puts in the take hash."""
    out: dict = {}
    for room in scene.rooms:
        for _, pid, prop, screen in screens_of(room.data):
            video = video_path(document, screen)
            if not video.is_file():
                raise ScreenError(f"sala {room.id!r}, {pid!r}: o vídeo da tela não existe: {video}")
            out.setdefault(room.id, []).append(({
                "prop": pid, "video": sha256_file(video), "start": float(screen.get("start", 0.0)),
                "end": None if "end" not in screen else float(screen["end"]), "frames": room.frames,
                "size": list(frame_size(prop["procedural"]))}, video))
    return out


def _filter(material: dict) -> str:
    """The video's interval at the scene's rate, whole on the screen (black bars, never stretched)."""
    w, h = material["size"]
    trim = f"trim=start={material['start']}" + ("" if material["end"] is None else f":end={material['end']}")
    return (f"{trim},setpts=PTS-STARTPTS,fps={R.FRAME['fps']},"
            f"scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos:in_color_matrix=bt709,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black,format=rgb24")


def prepare(material: dict, video: Path, root: Path | None = None, log=print) -> Path:
    """screen.json of the sequence (extracted now, or reused from the cache)."""
    root = Path(root) if root else cache_root() / "screens"
    # the prop's name is not part of the key: two screens with the same video share one sequence
    source = {k: v for k, v in material.items() if k != "prop"}
    key = hashlib.sha256(canonical_json({"schema": KEY_SCHEMA, "material": source})).hexdigest()
    dest, manifest = root / key, root / key / "screen.json"
    if manifest.is_file():
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
            if data.get("schema") == SCHEMA and data.get("version") == VERSION:
                return manifest
        except (OSError, ValueError):
            pass
    frames = material["frames"]
    root.mkdir(parents=True, exist_ok=True)
    tmp = root / f".{key[:16]}.{uuid.uuid4().hex[:8]}.tmp"
    tmp.mkdir()
    try:
        run = subprocess.run([ffmpeg_path(), "-hide_banner", "-nostdin", "-v", "error", "-i", str(video), "-map", "0:v:0",
                              "-vf", _filter(material), "-frames:v", str(frames), "-fps_mode", "passthrough",
                              "-start_number", "0", str(tmp / "s%06d.png")], capture_output=True, timeout=1800)
        got = sorted(tmp.glob("s*.png"))
        if run.returncode != 0 or not got:
            raise ScreenError(f"{video}: nenhum quadro no intervalo da tela "
                              f"({run.stderr.decode('utf-8', 'replace')[-300:].strip() or 'o vídeo acaba antes de start'})")
        log(f"tela {material['prop']}: {len(got)} quadro(s) de {video.name}, {material['size'][0]}x{material['size'][1]}"
            + (f"; o último fica até o fim da sala ({frames} quadros)" if len(got) < frames else ""))
        listing = [{"file": p.name, "sha256": sha256_file(p)} for p in got]
        listing += [listing[-1]] * (frames - len(got))
        data = {"schema": SCHEMA, "version": VERSION, "material": source, "width": material["size"][0],
                "height": material["size"][1], "frames": listing}
        (tmp / "screen.json").write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
        shutil.rmtree(dest, ignore_errors=True)       # an entry that failed the check above
        try:
            os.replace(tmp, dest)
        except OSError:
            if not manifest.is_file():                # another run published the same key first
                raise
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return manifest


def input_entries(scene, document: Path, log=print, root: Path | None = None) -> list[dict]:
    """The render input's `screens[]`: material and prepared sequence of every live screen."""
    out = []
    for room_id, items in materials(scene, document).items():
        for material, video in items:
            manifest = prepare(material, video, root, log)
            out.append({"room": room_id, "prop": material["prop"], "material": material,
                        "sequence": {"path": str(manifest.resolve()), "sha256": sha256_file(manifest)}})
    return out


# ---------------------------------------------------------------- flash forecast (N0)


def occupied_px(scene, room, prop_index: int, camera_at) -> float:
    """Largest area, in px of the 1080x1920 frame, of the screen's box over the frames of the room.
    `camera_at(k)` gives the camera of room frame k (scene3d.lint.projection.camera_at)."""
    from scene3d.builder import plan
    from scene3d.lint import boxes
    pl = boxes.placements(room.data, scene.library)[prop_index]
    spec = R.PROCEDURAL_PROPS[pl.kind]["screen"]
    (w, h), (cx, cy, cz) = spec["size"], spec["center"]
    pts = []
    for sx in (-0.5, 0.5):
        for sy in (-0.5, 0.5):
            r = plan.rotate_y(tuple(v * pl.scale for v in (cx + sx * w, cy + sy * h, cz)), pl.rotation)
            pts.append(tuple(pl.at[i] + r[i] for i in range(3)))
    fw, fh = R.FRAME["width"], R.FRAME["height"]
    static = scene.data["camera"]["rig"] == "static"
    best = 0.0
    for k in (0,) if static else range(room.frames):
        proj = [camera_at(k).project(p, fw, fh) for p in pts]
        if any(d <= 0.05 for _, _, d in proj):
            return float(fw * fh)                     # the lens crosses the screen: it fills the frame
        us, vs = [u for u, _, _ in proj], [v for _, v, _ in proj]
        best = max(best, max(0.0, min(max(us), fw) - max(min(us), 0.0)) * max(0.0, min(max(vs), fh) - max(min(vs), 0.0)))
    return best


def video_luminance(material: dict, video: Path) -> list[float]:
    """Mean relative luminance (WCAG) of the screen at every room frame, from a 16x9 reduction."""
    import numpy as np

    from .flashcheck import _linear_table
    chain = _filter(material).rsplit(",format=", 1)[0] + ",scale=16:9:flags=area"
    run = subprocess.run([ffmpeg_path(), "-hide_banner", "-nostdin", "-v", "error", "-i", str(video), "-map", "0:v:0",
                          "-vf", chain, "-frames:v", str(material["frames"]), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, timeout=1800)
    n = len(run.stdout) // (16 * 9 * 3)
    if run.returncode != 0 or n == 0:
        raise ScreenError(f"{video}: nenhum quadro no intervalo da tela")
    rgb = _linear_table()[np.frombuffer(run.stdout[:n * 16 * 9 * 3], np.uint8).reshape(n, 144, 3)]
    lum = (rgb @ np.array([0.2126, 0.7152, 0.0722])).mean(axis=1).tolist()
    return lum + [lum[-1]] * (material["frames"] - n)


def flash_forecast(scene, document: Path, camera_at) -> list[dict]:
    """The flash rule (scene3d.lint.flash) on each live screen, as a light event of the room:
    [{"room", "prop", "areaPx", "worst": FlashWindow or None}]. A screen smaller than the rule's area
    (a quarter of the 10-degree field) cannot break it, and its video is not even read.
    `camera_at(room, k)` gives the camera of a room frame."""
    from scene3d.lint import flash
    out = []
    by_room = materials(scene, document)
    for room in scene.rooms:
        for (index, pid, _, screen), (material, video) in zip(screens_of(room.data), by_room.get(room.id, [])):
            area = occupied_px(scene, room, index, lambda k, r=room: camera_at(r, k))
            worst = None
            if area >= flash.FLASH_AREA_FRACTION * flash.FLASH_FIELD_PX ** 2:
                det = flash.FlashDetector(scene.fps)
                gain = float(screen.get("brightness", R.SCREEN["brightness"]))
                for k, v in enumerate(video_luminance(material, video)):
                    det.add(room.start_frame + k, [min(1.0, v * gain)])
                worst = det.too_many()
            out.append({"room": room.id, "prop": pid, "areaPx": round(area), "worst": worst})
    return out
