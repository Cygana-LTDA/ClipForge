"""The person of a take as an RGBA PNG sequence for the builder (`clipforge.scene3d-person` v1).

Blender reads PNGs, not the ad's fgr.mp4 + pha.mp4, so the render command extracts one PNG per
room frame (straight alpha: the fgr colour + the pha alpha after the layer's `alpha` levels) into
the render cache, `<cache>/people/<key>/p000000.png ...`, with a manifest `person.json`:

    {"schema": "clipforge.scene3d-person", "version": 1, "mode": "layer" | "card",
     "matte": {fgr, pha (SHA-256), base, pad, lead, frames, alpha},  <- the take hash's material
     "width", "height", "frames": [{"file": "p000000.png", "sha256": "..."}, ...]}

The render input carries the manifest's path and SHA-256 (validate_render_input re-hashes it);
the builder hashes every PNG against the manifest before loading it, so a frame the cache lost or
changed stops the render instead of casting another shadow.

Size: the layer mode only needs the silhouette for a soft shadow, so it is extracted at half size
(540 px wide); the card shows the person and keeps the full matte size. The key covers the
material, the mode and the size, so the two never share an entry. Frames before the layer file
starts (pad > lead) repeat the first frame, as the ad's tpad clone does.

The folder appears atomically: written under a temporary name and renamed; a reader never sees half
a sequence. A sequence whose manifest exists is reused without re-hashing (the builder checks).
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import uuid
from pathlib import Path

from scene3d.render.tools import cache_root, ffmpeg_path
from scene3d.validate.issues import canonical_json

from .footage import Footage

SCHEMA = "clipforge.scene3d-person"
VERSION = 1
KEY_SCHEMA = "scene3d-person-seq/1"
SCALE = {"layer": 0.5, "card": 1.0}
MATTE_KEYS = ("fgr", "pha", "base", "pad", "lead", "frames", "alpha")


class SequenceError(RuntimeError):
    pass


def matte_part(material: dict) -> dict:
    return {k: material[k] for k in MATTE_KEYS}


def size_for(mode: str, size) -> tuple[int, int]:
    s = SCALE[mode]
    return (max(2, int(round(size[0] * s / 2)) * 2), max(2, int(round(size[1] * s / 2)) * 2))


def sequence_key(material: dict, mode: str) -> str:
    m = {"schema": KEY_SCHEMA, "matte": matte_part(material), "mode": mode,
         "size": list(size_for(mode, material["size"]))}
    return hashlib.sha256(canonical_json(m)).hexdigest()


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load_manifest(path: Path) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("schema") != SCHEMA or data.get("version") != VERSION:
        raise SequenceError(f"{path}: não é um {SCHEMA} v{VERSION}")
    return data


def prepare(material: dict, footage: Footage, mode: str, root: Path | None = None, log=print) -> Path:
    """person.json of the take's sequence (extracted now or reused)."""
    if mode not in SCALE:
        raise SequenceError(f"modo {mode!r} sem sequência")
    root = Path(root) if root else cache_root() / "people"
    key = sequence_key(material, mode)
    dest = root / key
    manifest = dest / "person.json"
    if manifest.is_file():
        try:
            load_manifest(manifest)
            return manifest
        except (OSError, ValueError, SequenceError):
            pass
    frames = int(material["frames"])
    clamp = max(0, int(material["pad"]) - int(material["lead"]))
    first = int(material["base"]) + max(0, int(material["lead"]) - int(material["pad"]))
    count = frames - clamp
    w, h = size_for(mode, material["size"])
    root.mkdir(parents=True, exist_ok=True)
    tmp = root / f".{key[:16]}.{uuid.uuid4().hex[:8]}.tmp"
    tmp.mkdir()
    try:
        trim = f"trim=start_frame={first}:end_frame={first + count},setpts=PTS-STARTPTS"
        alpha = f"[1:v]{trim},format=gray"
        if material.get("alpha"):
            lo, hi = material["alpha"]
            alpha += f",lut=c0='clip((val-{lo})*255/{hi - lo},0,255)'"
        graph = (f"[0:v]{trim},scale={w}:{h}:flags=bicubic:in_color_matrix=bt709:in_range=tv,format=rgb24[c];"
                 f"{alpha},scale={w}:{h}:flags=bicubic[a];[c][a]alphamerge,format=rgba[o]")
        log(f"pessoa ({mode}): {count} quadro(s) de {Path(footage.fgr).name} a partir de {first}, {w}x{h}")
        run = subprocess.run([ffmpeg_path(), "-hide_banner", "-nostdin", "-v", "error", "-i", str(footage.fgr),
                              "-i", str(footage.pha), "-filter_complex", graph, "-map", "[o]", "-fps_mode", "passthrough",
                              "-start_number", "0", str(tmp / "q%06d.png")], capture_output=True, timeout=1800)
        got = sorted(tmp.glob("q*.png"))
        if run.returncode != 0 or len(got) != count:
            raise SequenceError(f"FFmpeg extraiu {len(got)} de {count} quadros da pessoa "
                                f"({run.stderr.decode('utf-8', 'replace')[-300:]})")
        listing = []
        for k in range(frames):
            src = tmp / f"q{max(0, k - clamp):06d}.png"
            dst = tmp / f"p{k:06d}.png"
            if k < clamp:
                shutil.copyfile(src, dst)
            else:
                os.replace(src, dst)
            listing.append({"file": dst.name, "sha256": _sha(dst)})
        for q in tmp.glob("q*.png"):
            q.unlink()
        data = {"schema": SCHEMA, "version": VERSION, "mode": mode, "matte": matte_part(material),
                "width": w, "height": h, "frames": listing}
        (tmp / "person.json").write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
        try:
            os.replace(tmp, dest)
        except OSError:
            if not manifest.is_file():         # another run published the same key first: keep it
                raise
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return manifest
