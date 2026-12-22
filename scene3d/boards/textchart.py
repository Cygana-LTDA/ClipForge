"""The chart that calibrates registry.TEXT_MAX_GLYPH_PX (docs/index.html#cenario-3d-catalogo).

The limit of the legibility rule (6 px, scene3d/lint/text.py) is a planning number. To measure it, a
poster with rows of capitals from 4 to 24 px high is rendered in N4, in the room, by the same path as
any prop: the Cycles samples, the denoiser and the texture filter are what decides whether 6 px of a
letter can be read, so a chart drawn straight on the frame would measure something else.

make_chart() writes, in a folder outside Git and with no download:

- cartaz/: the poster as a glTF (its texture drawn by FFmpeg) and a private catalog with it alone;
- sala.json and edit.json: a bare room with the poster square to a static camera, at the distance
  where one metre is PX_PER_M pixels of the 1080x1920 frame;
- gabarito.json: the letters of every row, its contrast and its height measured on the texture (not the
  font size asked for);
- leitura.json: the same rows, empty, for whoever reads the rendered frame.

The letters are the ten of the Sloan charts, drawn at random so that no word helps the reader. Rows come
in two contrasts, because a mark on a product is rarely black on white. score() compares a reading
with the key: a person's on a phone gives the limit of the error, a local OCR's (run apart, never
part of the build) the limit of the warning.
"""
from __future__ import annotations

import hashlib
import json
import random
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from scene3d.library.imagesize import texture_2k
from scene3d.lint.projection import focal_px
from scene3d.person import media
from scene3d.render.tools import ffmpeg_path
from scene3d.validate import registry as R

from . import draw

CHART_SCHEMA = "clipforge.scene3d-text-chart"
SIZES_PX = (24, 20, 16, 14, 12, 10, 9, 8, 7, 6, 5, 4)        # cap height on the 1080x1920 frame, top down
CONTRASTS = {"A": ("alto", (20, 20, 20), (236, 236, 236)), "B": ("baixo", (92, 92, 92), (150, 150, 150))}
LETTERS = "CDHKNORSVZ"
PER_ROW = 5
SEED = 7
OVERSAMPLE = 4                  # texture px per frame px: the renderer minifies it, as it does a real texture
WIDTH_PX, HEIGHT_PX = 860, 520  # the poster on the frame
THICK_M = 0.02
FOCAL_MM = 26
CAMERA_H, CAMERA_Z, POSTER_Z = 1.3, 0.9, -0.6
PX_PER_M = focal_px(FOCAL_MM, R.FRAME["width"], R.FRAME["height"]) / (CAMERA_Z - POSTER_Z)
READ_SHARE = 0.8                # a row counts as read with this share of its letters right


def chart_rows(seed: int = SEED) -> list[dict]:
    """The rows, top down, one per size and contrast. The same seed always gives the same letters."""
    rng = random.Random(seed)
    return [{"row": f"{c}{i + 1}", "contrast": CONTRASTS[c][0], "nominalPx": s, "letters": "".join(rng.sample(LETTERS, PER_ROW))}
            for c in CONTRASTS for i, s in enumerate(SIZES_PX)]


def _drawtext(canvas: np.ndarray, items: list[tuple[str, int, int, int, tuple]]) -> np.ndarray:
    """(text, x, y, font size, colour) over the canvas, by FFmpeg (draw.py says why files, not escapes)."""
    with tempfile.TemporaryDirectory(prefix="scene3d-chart-") as tmp:
        t = Path(tmp)
        shutil.copyfile(draw.font(), t / "font.ttf")
        media.write_png(t / "canvas.png", canvas)
        filters = []
        for i, (text, x, y, size, color) in enumerate(items):
            (t / f"t{i}.txt").write_text(text, encoding="utf-8")
            filters.append(f"drawtext=expansion=none:fontfile=font.ttf:textfile=t{i}.txt:x={x}:y={y}:fontsize={size}"
                           ":fontcolor=0x%02X%02X%02X" % color)
        (t / "graph.txt").write_text(",".join(filters), encoding="utf-8")
        run = subprocess.run([ffmpeg_path(), "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", "canvas.png",
                              "-/vf", "graph.txt", "-frames:v", "1", "out.png"], cwd=t, capture_output=True, timeout=300)
        if run.returncode != 0 or not (t / "out.png").is_file():
            raise RuntimeError(f"FFmpeg não desenhou o cartaz: {run.stderr.decode('utf-8', 'replace')[-400:]}")
        return media.read_image(t / "out.png")


def _ink(img: np.ndarray, background: tuple) -> tuple[int, int]:
    """First and last row of `img` that differ from the background by half the contrast drawn."""
    diff = np.abs(img.astype(int) - np.array(background)).max(axis=2)
    ys = np.nonzero((diff > diff.max() / 2).any(axis=1))[0]
    return int(ys.min()), int(ys.max())


def draw_poster(rows: list[dict]) -> np.ndarray:
    """The poster's texture; every row gains `px`, the height of its capitals measured on the drawing."""
    k = OVERSAMPLE
    canvas = np.empty((HEIGHT_PX * k, WIDTH_PX * k, 3), np.uint8)
    half = WIDTH_PX * k // 2
    for i, (_, _, back) in enumerate(CONTRASTS.values()):
        canvas[:, i * half:(i + 1) * half] = back
    # cap height over font size of the font in use, measured on an H
    probe = np.full((600, 600, 3), 255, np.uint8)
    top, bottom = _ink(_drawtext(probe, [("H", 80, 80, 400, (0, 0, 0))]), (255, 255, 255))
    ratio = (bottom - top + 1) / 400
    items, spans = [], []
    for i, c in enumerate(CONTRASTS):
        y = 24 * k
        for r in (r for r in rows if r["row"][0] == c):
            size = round(r["nominalPx"] * k / ratio)
            pitch = (r["nominalPx"] + 30) * k
            items.append((" ".join(r["letters"]), i * half + 30 * k, y, size, CONTRASTS[c][1]))
            spans.append((r, i, y, y + pitch))
            y += pitch
    img = _drawtext(canvas, items)
    for r, i, y0, y1 in spans:
        a, b = _ink(img[y0:y1, i * half:(i + 1) * half], CONTRASTS[r["row"][0]][2])
        r["px"] = round((b - a + 1) / k, 2)
    return img


def _gltf(folder: Path, name: str, w: float, d: float, h: float) -> None:
    """A box standing on its bottom centre: the front (+z) shows the texture, the rest is plain."""
    x, z = w / 2, d / 2
    front = [(-x, 0, z), (x, 0, z), (x, h, z), (-x, h, z)]
    uv = [(0, 1), (1, 1), (1, 0), (0, 0)]
    sides = [[(x, 0, -z), (-x, 0, -z), (-x, h, -z), (x, h, -z)], [(-x, 0, -z), (-x, 0, z), (-x, h, z), (-x, h, -z)],
             [(x, 0, z), (x, 0, -z), (x, h, -z), (x, h, z)], [(-x, h, z), (x, h, z), (x, h, -z), (-x, h, -z)],
             [(-x, 0, -z), (x, 0, -z), (x, 0, z), (-x, 0, z)]]
    blob, views, accessors = b"", [], []

    def add(rows, fmt, kind, component, bounds=False):
        nonlocal blob
        data = b"".join(struct.pack(fmt, *r) for r in rows)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)})
        acc = {"bufferView": len(views) - 1, "componentType": component, "count": len(rows), "type": kind}
        if bounds:
            acc.update(min=[min(r[i] for r in rows) for i in range(3)], max=[max(r[i] for r in rows) for i in range(3)])
        accessors.append(acc)
        blob += data + b"\0" * (-len(data) % 4)
        return len(accessors) - 1

    def quads(n):
        return [(4 * q + i,) for q in range(n) for i in (0, 1, 2, 0, 2, 3)]
    prims = [{"attributes": {"POSITION": add(front, "<3f", "VEC3", 5126, True), "TEXCOORD_0": add(uv, "<2f", "VEC2", 5126)},
              "indices": add(quads(1), "<H", "SCALAR", 5123), "material": 0},
             {"attributes": {"POSITION": add([p for s in sides for p in s], "<3f", "VEC3", 5126, True)},
              "indices": add(quads(5), "<H", "SCALAR", 5123), "material": 1}]
    data = {"asset": {"version": "2.0", "generator": "scene3d.boards.textchart"}, "scene": 0, "scenes": [{"nodes": [0]}],
            "nodes": [{"name": name, "mesh": 0}], "meshes": [{"name": name, "primitives": prims}],
            "materials": [{"name": "frente", "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0.0,
                                                                      "roughnessFactor": 1.0}},
                          {"name": "lados", "pbrMetallicRoughness": {"baseColorFactor": [0.5, 0.5, 0.5, 1.0],
                                                                     "metallicFactor": 0.0, "roughnessFactor": 1.0}}],
            "textures": [{"source": 0}], "images": [{"uri": f"{name}.png"}],
            "accessors": accessors, "bufferViews": views, "buffers": [{"uri": f"{name}.bin", "byteLength": len(blob)}]}
    (folder / f"{name}.bin").write_bytes(blob)
    (folder / f"{name}.gltf").write_text(json.dumps(data, indent=1), encoding="utf-8")


def _library(root: Path, name: str, size: list[float]) -> dict:
    """A catalog with the poster alone. The catalog schema asks for a source and download URLs: the
    ones here point nowhere real and are never fetched, the files are the ones just written."""
    files = []
    for role, suffix in (("gltf", ".gltf"), ("geometry", ".bin"), ("texture", ".png")):
        data = (root / "cartaz" / f"{name}{suffix}").read_bytes()
        files.append({"path": f"cartaz/{name}{suffix}", "role": role, "bytes": len(data),
                      "url": f"https://dl.polyhaven.org/gerado-localmente/{name}{suffix}",
                      "sha256": hashlib.sha256(data).hexdigest()})
    return {"schema": "clipforge.scene3d-library", "version": 1, "assets": [
        {"id": name, "kind": "model", "title": "Cartaz de calibração do texto (gerado localmente)",
         "license": {"id": "CC0-1.0", "url": "https://creativecommons.org/publicdomain/zero/1.0/"},
         "source": {"name": "ClipForge (gerado)", "page": "https://creativecommons.org/publicdomain/zero/1.0/"},
         "authors": ["ClipForge"], "files": files, "scale": 1.0, "size": size,
         "budget": {"texture2k": round(texture_2k(root / "cartaz" / f"{name}.png"), 4), "triangles": 12}}]}


def _write(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def make_chart(out: Path, seed: int = SEED) -> dict:
    """Writes the chart's room (module docstring) and returns the paths, with `frame` to render."""
    out = Path(out).resolve()
    name = "cartaz_texto"
    (out / "cartaz").mkdir(parents=True, exist_ok=True)
    rows = chart_rows(seed)
    media.write_png(out / "cartaz" / f"{name}.png", draw_poster(rows))
    size = [round(WIDTH_PX / PX_PER_M, 4), THICK_M, round(HEIGHT_PX / PX_PER_M, 4)]
    _gltf(out / "cartaz", name, *size)
    _write(out / "library.json", _library(out, name, size))
    _write(out / "edit.json", {"schema": "clipforge.vertical-ad-edit", "version": 2, "title": "Calibração do texto",
                               "brand": "pixel", "language": "pt", "fps": R.FRAME["fps"],
                               "sources": {"CAM": {"file": "sem-gravacao.mov"}},
                               "takes": [{"id": "R1", "source": "CAM", "start": 0.0, "end": 1.0, "text": "", "audio": "mute"}]})
    _write(out / "sala.json", {
        "schema": "clipforge.scene3d-document", "version": 1, "brand": "pixel", "title": "Calibração do texto",
        "frame": dict(R.FRAME), "timing": {"edit": "edit.json", "takes": ["R1"]},
        "look": {"preset": "escritorio-dia", "seed": seed},
        "camera": {"rig": "static", "height": CAMERA_H, "focal": FOCAL_MM, "distance": CAMERA_Z},
        "rooms": [{"id": "cartaz", "kit": "escritorio-pequeno", "size": [3.0, 2.4, 2.6], "take": "R1",
                   "props": [{"id": "cartaz", "asset": name,
                              "at": [0.0, round(CAMERA_H - size[2] / 2, 4), round(POSTER_Z - THICK_M / 2, 4)]}],
                   "lights": [{"preset": "teto-fluorescente", "at": [0.0, 2.55, -0.4]}]}]})
    _write(out / "gabarito.json", {"schema": CHART_SCHEMA, "version": 1, "seed": seed, "limitPx": R.TEXT_MAX_GLYPH_PX,
                                   "rows": rows})
    _write(out / "leitura.json", {r["row"]: "" for r in rows})
    return {"document": out / "sala.json", "library": out / "library.json", "assets_root": out, "key": out / "gabarito.json",
            "reading": out / "leitura.json", "frame": 0}


def render_chart(chart: dict, out: Path, *, profile: str = "N4", queue: bool = True, blender=None, log=print) -> Path:
    """The chart's frame, through the render command's queue and cache."""
    from scene3d.library.catalog import load_library
    from scene3d.render import pipeline
    req = pipeline.Request(document=chart["document"], profile=profile, out_dir=Path(out) / "render", frames=[chart["frame"]],
                           library=load_library(chart["library"]), assets_root=chart["assets_root"], queue=queue, log=log)
    return Path(pipeline.render(req, blender)["frames"][0]["file"])


def score(key: dict, reading: dict) -> dict:
    """Letters right, by position, of every row, and per contrast the smallest height from which every
    larger row was read (READ_SHARE of its letters): one lucky small row does not lower the limit."""
    if key.get("schema") != CHART_SCHEMA or key.get("version") != 1:
        raise ValueError("o gabarito não é de um cartaz de calibração (clipforge.scene3d-text-chart v1)")
    unknown = sorted(set(reading) - {r["row"] for r in key["rows"]})
    if unknown:
        raise ValueError(f"linhas que o cartaz não tem: {', '.join(unknown)}")
    rows, limits = [], {}
    for r in key["rows"]:
        got = "".join(str(reading.get(r["row"], "")).split()).upper()
        right = sum(a == b for a, b in zip(got, r["letters"]))
        rows.append({"row": r["row"], "contrast": r["contrast"], "px": r["px"], "right": right, "of": len(r["letters"])})
    for contrast in dict.fromkeys(r["contrast"] for r in rows):
        limits[contrast] = None
        for r in sorted((r for r in rows if r["contrast"] == contrast), key=lambda r: -r["px"]):
            if r["right"] < READ_SHARE * r["of"]:
                break
            limits[contrast] = r["px"]
    return {"rows": rows, "readableFromPx": limits}
