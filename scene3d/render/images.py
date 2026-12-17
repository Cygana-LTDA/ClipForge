"""Decoded pixels of the rendered PNGs: hash and comparison (determinism, docs/modulo-cenario-3d.md
sections 5 and 7.9; benchmarks.md section 5).

The PNGs are decoded by FFmpeg to raw RGB, so the venv needs only numpy (for the comparison) and
no image library. FFmpeg's output is untrusted process output: the byte count must be exactly
width x height x 3 of the PNG header, or the read fails.

pixel_hash() hashes the decoded pixels and their shape, never the file: the PNG bytes also depend
on zlib and on metadata, and the question is whether the picture repeats.

compare() applies registry.FRAME_TOLERANCE (decided by the user on 16/12/2026): profiles marked
"exact" (Workbench) must give the same pixel hash; the others (EEVEE, Cycles GPU with OIDN on the
GPU, which F0 saw vary 1-2 levels) pass with at most `maxLevel` levels of difference per channel,
at most `maxPixelShare` of the pixels different and PSNR >= `minPsnrDb`.
"""
from __future__ import annotations

import hashlib
import math
import subprocess
from pathlib import Path

from scene3d.library.imagesize import image_info
from scene3d.validate import registry as R

from .tools import ffmpeg_path


class ImageError(RuntimeError):
    pass


def decode_rgb(path: Path) -> tuple[int, int, bytes]:
    """(width, height, raw RGB24 bytes) of a PNG."""
    path = Path(path)
    w, h, _ = image_info(path)
    run = subprocess.run([ffmpeg_path(), "-hide_banner", "-nostdin", "-v", "error", "-i", str(path),
                          "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, timeout=120)
    if run.returncode != 0 or len(run.stdout) != w * h * 3:
        raise ImageError(f"{path}: FFmpeg devolveu {len(run.stdout)} bytes para {w}x{h}x3 (código {run.returncode})")
    return w, h, run.stdout


def pixel_hash(path: Path) -> str:
    w, h, raw = decode_rgb(path)
    digest = hashlib.sha256(f"rgb24 {w}x{h}\n".encode())
    digest.update(raw)
    return digest.hexdigest()


def sequence_pixel_hashes(frames_dir: Path, first: int, count: int, width: int, height: int) -> list[str]:
    """pixel_hash() of f%06d.png from `first`, `count` frames, decoded by ONE FFmpeg process (a
    process per frame costs more than the Workbench render of the frame)."""
    frame_bytes = width * height * 3
    proc = subprocess.Popen([ffmpeg_path(), "-hide_banner", "-nostdin", "-v", "error", "-f", "image2",
                             "-start_number", str(first), "-i", str(Path(frames_dir) / "f%06d.png"),
                             "-frames:v", str(count), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    out = []
    try:
        for _ in range(count):
            raw = proc.stdout.read(frame_bytes)
            if len(raw) != frame_bytes:
                break
            digest = hashlib.sha256(f"rgb24 {width}x{height}\n".encode())
            digest.update(raw)
            out.append(digest.hexdigest())
        extra = proc.stdout.read(1)
    finally:
        proc.stdout.close()
        code = proc.wait(timeout=120)
    if code != 0 or len(out) != count or extra:
        raise ImageError(f"{frames_dir}: FFmpeg decodificou {len(out)} de {count} quadros (código {code})")
    return out


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def stats(a: Path, b: Path) -> dict:
    """Differences between two frames: max level, share of different pixels, PSNR (dB)."""
    import numpy as np
    wa, ha, ra = decode_rgb(a)
    wb, hb, rb = decode_rgb(b)
    if (wa, ha) != (wb, hb):
        return {"sameSize": False, "maxLevel": 255, "pixelShare": 1.0, "psnrDb": 0.0}
    x = np.frombuffer(ra, np.uint8).reshape(ha, wa, 3).astype(np.int16)
    y = np.frombuffer(rb, np.uint8).reshape(hb, wb, 3).astype(np.int16)
    diff = np.abs(x - y)
    mse = float(np.mean(diff.astype(np.float64) ** 2))
    return {"sameSize": True, "maxLevel": int(diff.max()), "pixelShare": float(np.mean(diff.max(axis=2) > 0)),
            "psnrDb": math.inf if mse == 0 else 10 * math.log10(255.0 ** 2 / mse)}


def compare(a: Path, b: Path, mode: str, tolerance: dict | None = None) -> dict:
    """{"ok", "mode", ...stats} for two renders of the same frame. `mode` is the profile's
    `determinism` ("exact" or "tolerance")."""
    tol = tolerance or R.FRAME_TOLERANCE
    if mode == "exact":
        ha, hb = pixel_hash(a), pixel_hash(b)
        out = {"ok": ha == hb, "mode": mode, "pixelSha256": [ha, hb]}
        if not out["ok"]:
            out.update(stats(a, b))
        return out
    if mode != "tolerance":
        raise ValueError(f"modo de comparação desconhecido {mode!r}")
    s = stats(a, b)
    ok = (s["sameSize"] and s["maxLevel"] <= tol["maxLevel"] and s["pixelShare"] <= tol["maxPixelShare"]
          and s["psnrDb"] >= tol["minPsnrDb"])
    return {"ok": ok, "mode": mode, **s, "tolerance": tol}
