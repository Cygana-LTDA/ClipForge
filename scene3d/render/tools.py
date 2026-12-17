"""Where the external programs and the folders of the render command are.

- Blender: %USERPROFILE%\\.cache\\clipforge\\blender\\<registry.BLENDER_VERSION>\\blender.exe (the
  pinned portable install of scripts/setup-scene3d.ps1), or $CLIPFORGE_SCENE3D_BLENDER.
- FFmpeg and ffprobe: $CLIPFORGE_FFMPEG, else the ones on PATH; ffprobe is looked up next to FFmpeg
  first, as both Windows distributions ship them together (animation/render/lib/encode.mjs).
- Render cache (frames and per-take chunks keyed by the cache key):
  %USERPROFILE%\\.cache\\clipforge\\scene3d-cache, or $CLIPFORGE_SCENE3D_CACHE. Outside the
  repository, which lives in OneDrive.
- GPU: the Vulkan device and the Cycles HIP device are picked by this name ($CLIPFORGE_SCENE3D_GPU,
  default the desktop's RX 9060 XT; renders run only on the desktop, decision of 16/12/2026).
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

from scene3d.validate import registry as R

BLENDER_ENV = "CLIPFORGE_SCENE3D_BLENDER"
FFMPEG_ENV = "CLIPFORGE_FFMPEG"
CACHE_ENV = "CLIPFORGE_SCENE3D_CACHE"
GPU_ENV = "CLIPFORGE_SCENE3D_GPU"
DEFAULT_GPU = "RX 9060 XT"


class ToolMissing(RuntimeError):
    pass


def blender_path() -> Path:
    override = os.environ.get(BLENDER_ENV)
    path = Path(override) if override else (Path.home() / ".cache" / "clipforge" / "blender" / R.BLENDER_VERSION
                                            / "blender.exe")
    if not path.is_file():
        raise ToolMissing(f"Blender {R.BLENDER_VERSION} não encontrado em {path} (scripts/setup-scene3d.ps1)")
    return path


def ffmpeg_path() -> str:
    override = os.environ.get(FFMPEG_ENV)
    found = override or shutil.which("ffmpeg")
    if not found:
        raise ToolMissing("FFmpeg não encontrado (PATH ou CLIPFORGE_FFMPEG)")
    return found


def ffprobe_path() -> str:
    ff = Path(ffmpeg_path())
    beside = ff.with_name("ffprobe" + ff.suffix)
    if beside.is_file():
        return str(beside)
    found = shutil.which("ffprobe")
    if not found:
        raise ToolMissing("ffprobe não encontrado ao lado do FFmpeg nem no PATH")
    return found


def cache_root() -> Path:
    override = os.environ.get(CACHE_ENV)
    return Path(override) if override else Path.home() / ".cache" / "clipforge" / "scene3d-cache"


def gpu_name() -> str:
    return os.environ.get(GPU_ENV) or DEFAULT_GPU
