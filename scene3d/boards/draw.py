"""Drawing for the boards: resize, guides, grid and labels (numpy + one FFmpeg drawtext pass).

Labels go through FFmpeg's drawtext with a font FILE copied next to the work files and the text in
`textfile`s, both relative to FFmpeg's working folder, and the filter graph read from a file with `-/vf`
(FFmpeg 7+; -filter_script is gone in 9): no fontconfig (it fails on Windows with
«Fontconfig error», see the ad's sheet.py) and no escaping of colons in Windows paths.
"""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from scene3d.person import media
from scene3d.render.tools import ffmpeg_path

ROOT = Path(__file__).resolve().parents[2]
FONTS = (ROOT / "skills" / "clipforge-vertical-ad" / "brands" / "pixel" / "fonts" / "Exo2-VF.ttf",
         Path("C:/Windows/Fonts/segoeuib.ttf"), Path("C:/Windows/Fonts/arialbd.ttf"), Path("C:/Windows/Fonts/arial.ttf"))
BG = (22, 22, 24)
UNSAFE = (235, 64, 52)
CAPTION = (0, 220, 255)
HEAD = (255, 0, 200)
TILE_W, TILE_H = 360, 640
LABEL_H = 78
PAD = 8


def font() -> Path:
    for f in FONTS:
        if f.is_file():
            return f
    raise FileNotFoundError("nenhuma fonte para os rótulos (Exo 2 da Pixel ou Segoe/Arial do Windows)")


def resize(img: np.ndarray, w: int, h: int) -> np.ndarray:
    """Bilinear resize (area-ish when shrinking by integer factors)."""
    H, W = img.shape[:2]
    if (W, H) == (w, h):
        return img.copy()
    if W % w == 0 and H % h == 0 and W // w == H // h:
        f = W // w
        return img.reshape(h, f, w, f, -1).mean(axis=(1, 3)).astype(np.uint8).reshape(h, w, *img.shape[2:])
    ys = (np.arange(h) + 0.5) * H / h - 0.5
    xs = (np.arange(w) + 0.5) * W / w - 0.5
    y0 = np.clip(np.floor(ys).astype(int), 0, H - 1)
    x0 = np.clip(np.floor(xs).astype(int), 0, W - 1)
    y1, x1 = np.clip(y0 + 1, 0, H - 1), np.clip(x0 + 1, 0, W - 1)
    fy, fx = np.clip(ys - y0, 0, 1)[:, None, None], np.clip(xs - x0, 0, 1)[None, :, None]
    f = img.astype(np.float32)
    if f.ndim == 2:
        f = f[..., None]
    out = (f[y0][:, x0] * (1 - fy) * (1 - fx) + f[y0][:, x1] * (1 - fy) * fx
           + f[y1][:, x0] * fy * (1 - fx) + f[y1][:, x1] * fy * fx)
    out = np.clip(out + 0.5, 0, 255).astype(np.uint8)
    return out[..., 0] if img.ndim == 2 else out


def rect(img: np.ndarray, box, color, scale: float, fill: float = 0.0, width: int = 2) -> None:
    """Outline (and optional translucent fill) of an output-pixel box on an image at `scale`."""
    H, W = img.shape[:2]
    x0, y0, x1, y1 = (int(round(v * scale)) for v in box)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x0 >= x1 or y0 >= y1:
        return
    c = np.array(color, np.float32)
    if fill:
        reg = img[y0:y1, x0:x1].astype(np.float32)
        img[y0:y1, x0:x1] = np.clip(reg * (1 - fill) + c * fill, 0, 255).astype(np.uint8)
    for sl in ((slice(y0, min(y1, y0 + width)), slice(x0, x1)), (slice(max(y0, y1 - width), y1), slice(x0, x1)),
               (slice(y0, y1), slice(x0, min(x1, x0 + width))), (slice(y0, y1), slice(max(x0, x1 - width), x1))):
        img[sl] = c.astype(np.uint8)


def guides(img: np.ndarray, *, unsafe: list, band, head=None, estimated: bool = False) -> np.ndarray:
    """The unsafe area of the destinations (one red tint over the union of their rectangles, with
    its outline), the caption band (cyan) and the head/neck box (magenta) on a tile. An `estimated`
    head box is dashed: its lower edge is a proportion of the body, not a neck that was found."""
    out = img.copy()
    H, W = out.shape[:2]
    s = W / 1080.0
    mask = np.zeros((H, W), bool)
    for box in unsafe:
        x0, y0, x1, y1 = (int(round(v * s)) for v in box)
        mask[max(0, y0):max(0, y1), max(0, x0):max(0, x1)] = True
    if mask.any():
        tint = np.array(UNSAFE, np.float32)
        out[mask] = np.clip(out[mask] * 0.8 + tint * 0.2, 0, 255).astype(np.uint8)
        edge = mask.copy()
        edge[1:-1, 1:-1] = mask[1:-1, 1:-1] & ~(mask[:-2, 1:-1] & mask[2:, 1:-1] & mask[1:-1, :-2] & mask[1:-1, 2:])
        out[edge] = UNSAFE
    if band is not None:
        rect(out, band, CAPTION, s, fill=0.12, width=2)
    if head is not None:
        before = out.copy() if estimated else None
        rect(out, head, HEAD, s, width=2)
        if estimated:
            yy, xx = np.mgrid[0:H, 0:W]
            gaps = (yy + xx) % 16 >= 9
            out[gaps] = before[gaps]
    return out


def board(tiles: list[tuple[np.ndarray, list[str]]], out: Path, title: str, cols: int = 5) -> Path:
    """Grid of tiles (already TILE_W x TILE_H) with a label of up to 3 lines over each, and a title."""
    n = max(1, len(tiles))
    cols = max(1, min(cols, n))
    rows = -(-n // cols)
    title_h = 44
    W = PAD + cols * (TILE_W + PAD)
    H = title_h + rows * (LABEL_H + TILE_H + PAD) + PAD
    canvas = np.empty((H, W, 3), np.uint8)
    canvas[:] = BG
    places = []
    for i, (tile, lines) in enumerate(tiles):
        r, c = divmod(i, cols)
        x = PAD + c * (TILE_W + PAD)
        y = title_h + r * (LABEL_H + TILE_H + PAD)
        canvas[y + LABEL_H:y + LABEL_H + TILE_H, x:x + TILE_W] = tile
        places.append((x, y, lines))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="scene3d-board-") as tmp:
        t = Path(tmp)
        shutil.copyfile(font(), t / "font.ttf")
        media.write_png(t / "canvas.png", canvas)
        filters = []
        fit = max(20, (W - 20) // 12)          # ~12 px per character at size 24
        (t / "title.txt").write_text(title if len(title) <= fit else title[: fit - 1] + "…", encoding="utf-8")
        filters.append("drawtext=expansion=none:fontfile=font.ttf:textfile=title.txt:x=10:y=10:fontsize=24:fontcolor=white")
        for i, (x, y, lines) in enumerate(places):
            for j, line in enumerate(lines[:3]):
                (t / f"l{i}_{j}.txt").write_text(line, encoding="utf-8")
                color = "white" if j == 0 else ("0xFFB0B0" if line.startswith("!") else "0xC8C8C8")
                size = 18 if j == 0 else 14
                filters.append(f"drawtext=expansion=none:fontfile=font.ttf:textfile=l{i}_{j}.txt:x={x + 4}:y={y + 6 + j * 24}:"
                               f"fontsize={size}:fontcolor={color}")
        (t / "graph.txt").write_text(",".join(filters), encoding="utf-8")
        run = subprocess.run([ffmpeg_path(), "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", "canvas.png",
                              "-/vf", "graph.txt", "-frames:v", "1", "board.png"], cwd=t,
                             capture_output=True, timeout=300)
        if run.returncode != 0 or not (t / "board.png").is_file():
            raise RuntimeError(f"FFmpeg não desenhou a prancha: {run.stderr.decode('utf-8', 'replace')[-400:]}")
        shutil.copyfile(t / "board.png", out)
    return out


def side_by_side(a: np.ndarray, b: np.ndarray, labels: tuple[str, str], out: Path) -> Path:
    """Before | after of one frame, with a label over each."""
    return board([(a, [labels[0]]), (b, [labels[1]])], out, f"{labels[0]}  ×  {labels[1]}", cols=2)
