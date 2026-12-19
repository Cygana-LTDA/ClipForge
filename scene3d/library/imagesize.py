"""Image headers (PNG, JPEG, OpenEXR) and the video-memory budget stored in the catalog's `budget`.

Only headers are read: no decoding, no third-party module. The budget is counted in the unit F0
measured on the RX 9060 XT (skills/clipforge-scene3d/references/benchmarks.md, section 10):

    "2k equivalents" of a texture = width x height / 2048^2, times 4 when the image is float
    (OpenEXR, 16-bit PNG, the HDRI): Cycles keeps a 2k 8-bit image as 16 MiB (RGBA8, no mipmaps)
    and a float one as four times that.
    triangles of a model = gltfinfo.gltf_info()["triangles"].

A GLB (Sketchfab) keeps its textures inside the file: they count like the texture files of a
`.gltf`, read from the GLB's binary chunk (gltfinfo.embedded_images).

The per-room limits and the VRAM forecast built on these two numbers are in
validate/registry.py (ROOM_BUDGET, VRAM_MODEL).
"""
from __future__ import annotations

import struct
from pathlib import Path

TEXTURE_2K_PIXELS = 2048 * 2048
# Bytes per pixel on the GPU at or above which an image counts as float (4x an 8-bit image).
FLOAT_BPP = 8


class ImageHeaderError(ValueError):
    pass


def _png(data: bytes) -> tuple[int, int, int]:
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise ImageHeaderError("PNG sem IHDR")
    w, h, depth = struct.unpack(">IIB", data[16:25])
    return w, h, 8 if depth == 16 else 4


_SOF = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}


def _jpeg(data: bytes) -> tuple[int, int, int]:
    i = 2
    while i + 4 <= len(data):
        if data[i] != 0xFF:
            raise ImageHeaderError("JPEG: marcador esperado")
        marker = data[i + 1]
        if marker == 0xFF:
            i += 1
            continue
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        (length,) = struct.unpack(">H", data[i + 2:i + 4])
        if marker in _SOF:
            h, w = struct.unpack(">HH", data[i + 5:i + 9])
            return w, h, 4
        i += 2 + length
    raise ImageHeaderError("JPEG sem SOF no cabeçalho lido")


def _exr(data: bytes) -> tuple[int, int, int]:
    if data[:4] != b"\x76\x2f\x31\x01":
        raise ImageHeaderError("EXR: assinatura inválida")
    i = 8
    window = None
    pixel_types = []
    while i < len(data):
        end = data.index(b"\0", i)
        name = data[i:end].decode("ascii")
        if not name:
            break
        tend = data.index(b"\0", end + 1)
        (size,) = struct.unpack("<i", data[tend + 1:tend + 5])
        value = data[tend + 5:tend + 5 + size]
        if name == "dataWindow":
            x0, y0, x1, y1 = struct.unpack("<iiii", value[:16])
            window = (x1 - x0 + 1, y1 - y0 + 1)
        elif name == "channels":
            j = 0
            while j < len(value) and value[j] != 0:
                cend = value.index(b"\0", j)
                (ptype,) = struct.unpack("<i", value[cend + 1:cend + 5])
                pixel_types.append(ptype)
                j = cend + 1 + 16
        i = tend + 5 + size
    if window is None or not pixel_types:
        raise ImageHeaderError("EXR sem dataWindow ou channels")
    bpp = 16 if 2 in pixel_types else 8          # 1 = HALF, 2 = FLOAT (32-bit), 0 = UINT
    return window[0], window[1], bpp


_READERS = {".png": _png, ".jpg": _jpeg, ".jpeg": _jpeg, ".exr": _exr}
# glTF names an embedded image by its mimeType (spec: image/jpeg or image/png)
_MIME_SUFFIX = {"image/png": ".png", "image/jpeg": ".jpg"}


def image_info_bytes(data: bytes, suffix: str) -> tuple[int, int, int]:
    """(width, height, GPU bytes per pixel) from the first bytes of an image of type `suffix`."""
    reader = _READERS.get(suffix.lower())
    if reader is None:
        raise ImageHeaderError(f"formato de imagem não suportado: {suffix}")
    return reader(data)


def image_info(path: Path, head_bytes: int = 1 << 18) -> tuple[int, int, int]:
    """(width, height, GPU bytes per pixel) from the file header."""
    with open(path, "rb") as f:
        data = f.read(head_bytes)
    return image_info_bytes(data, path.suffix)


def _to_2k(w: int, h: int, bpp: int) -> float:
    return w * h / TEXTURE_2K_PIXELS * (4 if bpp >= FLOAT_BPP else 1)


def texture_2k(path: Path) -> float:
    """2k equivalents of one image (module docstring)."""
    return _to_2k(*image_info(path))


def embedded_texture_2k(gltf_path: Path) -> float:
    """2k equivalents of the images inside a GLB (0 for a `.gltf`)."""
    from .gltfinfo import embedded_images
    total = 0.0
    for mime, data in embedded_images(gltf_path):
        suffix = _MIME_SUFFIX.get(mime)
        if suffix is None:
            raise ImageHeaderError(f"{gltf_path}: imagem embutida de tipo não suportado: {mime or 'sem mimeType'}")
        total += _to_2k(*image_info_bytes(data, suffix))
    return total


def estimate(files: list[tuple[str, Path]], nodes=None, exclude=None) -> dict:
    """{"texture2k", "triangles"} for [(role, local path)] of one asset. texture2k is rounded to 4
    decimals so the catalog stores the same number this function computes. `nodes` and `exclude`:
    the catalog's kept root nodes and dropped nodes of a model (triangles of the kept part only).
    Every texture counts, also one only a dropped node uses: the glTF import loads it anyway, so
    the budget stays on the safe side."""
    from .gltfinfo import gltf_info
    tex = 0.0
    tri = 0
    for role, path in files:
        if role in ("texture", "environment"):
            tex += texture_2k(path)
        elif role == "gltf":
            tri += gltf_info(path, nodes, exclude)["triangles"]
            tex += embedded_texture_2k(path)
    return {"texture2k": round(tex, 4), "triangles": tri}
