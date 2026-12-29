"""Teste de layout de um trecho com camadas, ANTES do recorte inteiro e do build.

Uso (da raiz do repositório):
    python verticalad/scripts/recorte/layout_test.py EDIT.json --take R3
        [--at 0.4,5.1,11.8] [--caption "texto da legenda"] [--out DIR]

Compõe 3 quadros do trecho exatamente como a placa do build (a imagem do trecho, as `takes[].layers`
com recorte, `feather` e `alpha`, a cor e o zoom do trecho; o `redact` fica de fora) e desenha por
cima uma legenda de teste na posição e no tamanho de `captions.style`/`takes[].caption`, com a fonte
da marca. Padrão: o começo, o meio e o fim do trecho. Com `"matte": "auto"`, recorta só esses
quadros (com o aquecimento, no cache compartilhado); com uma pasta do `matte.py`, usa o recorte
pronto. Grava em DIR (padrão: `layout/<take>` ao lado do `edit.json`):
  - `layout-<take>.png`: os 3 quadros lado a lado, com a faixa da legenda em ciano;
  - `<take>-<t>s.png`: cada quadro em 1080x1920, sem marcas;
  - `layout-<take>.json`: por quadro, a fração da faixa da legenda coberta pelas camadas.
Avisa quando a legenda cai sobre a pessoa (mais de 2% da faixa sob alfa > 50%). Nada é sobrescrito
(saída 2 quando um arquivo já existe; 1 para trecho ou instante inválido).

Por que (Cygana, react «site feito por IA», 07/12): o teste de layout usou um trecho sem gesto, e só
as prévias mostraram a mão cortada em linha reta na borda do iPhone e o encosto da cadeira
semitransparente; os ajustes (esmaecimento de 220 px, níveis 120–235) custaram duas rodadas de
recorte do vídeo inteiro (~0,5 s por quadro). Escolha em `--at` um instante com gesto e um com a
cadeira à vista, sobre a parte mais carregada do site.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import ad_files  # noqa: E402
import adcolor  # noqa: E402
import adlib  # noqa: E402
import capstyle  # noqa: E402
import layer_plan  # noqa: E402
import module_home  # noqa: E402
import plate_filters  # noqa: E402
import scene_mask  # noqa: E402
import take_plates  # noqa: E402
from media import media_tools  # noqa: E402

LAYOUT_SCHEMA = "clipforge.vertical-ad-layout"
COVER_WARN = 0.02           # fraction of the caption band under the layers that is reported
BAND_X = (90, 990)          # caption width budget of the template (fitSafe keeps it inside)


def default_times(k: adlib.Take, fps: int) -> list[float]:
    d = k.frames / fps
    edge = min(0.4, d / 4)
    return [round(edge, 3), round(d / 2, 3), round(max(edge, d - edge - 1 / fps), 3)]


def shifted(k: adlib.Take, t: float, fps: int) -> adlib.Take:
    """The take reduced to the one frame at t s from its start: the image (unless frozen) and every
    layer advance by t, so the composition is the plate's frame at t."""
    frame = int(round(t * fps))
    dt = frame / fps
    pic = k.picture
    if pic and not k.video_freeze:
        pic = {**pic, "start": float(pic["start"]) + dt}
    layers = [{**l, "start": l["start"] + dt} for l in (k.layers or [])]
    return dataclasses.replace(k, start=k.start + dt if not k.picture else k.start, picture=pic, frames=1,
                               layers=layers or None, redact=None)


def brand_font(ed: adlib.Edit) -> str | None:
    kit = module_home.BRANDS_DIR / str(ed.data.get("brand", "")) / "brand.json"
    if kit.is_file():
        f = (json.loads(kit.read_text(encoding="utf-8")).get("font") or {}).get("file")
        if f and (kit.parent / f).is_file():
            return str(kit.parent / f)
    import preview
    return preview.find_font()


def caption_box(ed: adlib.Edit, k: adlib.Take) -> dict:
    s = capstyle.resolve((ed.data.get("captions") or {}).get("style"), k.caption)
    y, size = float(s.get("y", 1180)), float(s.get("size", 64))
    half = 0.7 * size                 # one line of text: ascender to descender around the centre
    return {"y": y, "size": size, "top": int(round(y - half)), "bottom": int(round(y + half))}


def compose_frame(ed: adlib.Edit, k: adlib.Take, out: Path, mask: Path, clock: int | None = None) -> None:
    """One frame of the plate (image + layers + grade + zoom) to `out`, and the layers' alpha placed
    on the 1080x1920 frame to `mask` (black where no layer covers). `clock`: the frame of the ad it is, for a grade that moves."""
    tonemap = layer_plan.wants_tonemap(k.video_tonemap, lambda: media_tools.is_hdr(ad_files.take_picture(k)))
    plans = layer_plan.layer_plans(ed, k, 1, 0)
    src = ad_files.take_picture(k)
    colour = adcolor.plate(ed, k, tonemap, clock=clock, count=1, split=bool(plans))
    if not plans:
        vf = plate_filters.take_video_filter(ed, k, tonemap, colour=colour)
        media_tools.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{k.video_start:.4f}", "-i", src, "-frames:v", "1",
                         "-vf", vf, "-update", "1", str(out)])
        media_tools.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=1080x1920", "-frames:v", "1",
                         "-pix_fmt", "gray", "-update", "1", str(mask)])
        return
    front = scene_mask.take_mask(ed, k)
    graph = plate_filters.layered_graph(ed, k, tonemap, plans, "", front, colour)
    # every layer also goes, as its alpha, onto a black frame at the same x, y
    marks = ["color=c=black:s=1080x1920,format=gray[m0]"]
    for j, p in enumerate(plans):
        graph = graph.replace(f"[L{p.i}]overlay", f"[L{p.i}o]overlay", 1)
        graph += f";[L{p.i}]split[L{p.i}o][L{p.i}m]"
        marks.append(f"[L{p.i}m]alphaextract[a{j}];[m{j}][a{j}]overlay=x={p.at[0]}:y={p.at[1]}[m{j + 1}]")
    graph += ";" + ";".join(marks)
    files = {scene_mask.TOKEN: str(front.file())} if front else {}
    for p in plans:
        files.update(p.resolve(out.parent))
    args = ["-ss", f"{k.video_start:.4f}", "-i", src, *[a for p in plans for a in p.inputs],
            *(front.inputs(ed.fps) if front else [])]
    media_tools.run(["ffmpeg", "-v", "error", "-y", *[files.get(a, a) for a in args], "-filter_complex", graph,
                     "-map", "[v]", "-frames:v", "1", "-update", "1", str(out),
                     "-map", f"[m{len(plans)}]", "-frames:v", "1", "-pix_fmt", "gray", "-update", "1", str(mask)])


def read_gray(path: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(adlib.OUTPUT_H, adlib.OUTPUT_W)


def band_cover(mask: np.ndarray, box: dict) -> float:
    band = mask[max(0, box["top"]):min(adlib.OUTPUT_H, box["bottom"]), BAND_X[0]:BAND_X[1]]
    return float((band > 128).mean()) if band.size else 0.0


def sheet(frames: list[Path], times: list[float], box: dict, caption: str, font: str | None, out: Path) -> None:
    import preview
    ff = preview.ff_font(font)
    esc = lambda s: s.replace("\\", "\\\\").replace("'", "’").replace(":", "\\:").replace("%", "\\%")
    parts, ins = [], []
    for i, (f, t) in enumerate(zip(frames, times)):
        ins += ["-i", str(f)]
        parts.append(
            f"[{i}:v]drawtext={ff}text='{esc(caption)}':fontsize={box['size']:.0f}:fontcolor=white:borderw=4:"
            f"bordercolor=black@0.85:x=(w-text_w)/2:y={box['y']:.0f}-text_h/2,"
            f"drawbox=x={BAND_X[0]}:y={box['top']}:w={BAND_X[1] - BAND_X[0]}:h={box['bottom'] - box['top']}:color=cyan@0.9:t=4,"
            f"drawtext={ff}text='{t:.2f} s':fontsize=48:fontcolor=yellow:borderw=3:bordercolor=black:x=30:y=30,"
            f"scale=540:960[s{i}]")
    stack = "".join(f"[s{i}]" for i in range(len(frames))) + f"hstack=inputs={len(frames)}[v]" if len(frames) > 1 else "[s0]null[v]"
    graph = ";".join(parts) + ";" + stack
    media_tools.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", graph, "-map", "[v]", "-frames:v", "1",
                     "-update", "1", str(out)])


def layout_test(edit: str | Path, take: str, times: list[float] | None = None, caption: str | None = None,
                out: Path | None = None) -> dict:
    ed = adlib.load_edit(edit)
    if ed.version >= 2:
        take_plates.check_v2_sources(ed)
    adcolor.check(ed)
    k = ed.take(take)
    if k.video_ramp:
        raise ValueError(f"take {take}: rampa de velocidade não tem teste de layout (as camadas também não aceitam)")
    times = times or default_times(k, ed.fps)
    span = k.frames / ed.fps
    bad = [t for t in times if not 0 <= t < span]
    if bad:
        raise ValueError(f"take {take}: --at fora do trecho (0 a {span:.2f} s): {bad}")
    out = Path(out) if out else ed.path.parent / "layout" / take
    out.mkdir(parents=True, exist_ok=True)
    targets = [out / f"layout-{take}.png", out / f"layout-{take}.json"] + [out / f"{take}-{t:.2f}s.png" for t in times]
    exists = [p for p in targets if p.exists()]
    if exists:
        raise FileExistsError(f"já existe: {exists[0]} (não sobrescrevo)")
    box = caption_box(ed, k)
    words = caption or " ".join(k.text.split()[:3]) or "Legenda de teste"
    frames, report = [], []
    for t in times:
        f, m = out / f"{take}-{t:.2f}s.png", out / f".{take}-{t:.2f}s-alpha.png"
        compose_frame(ed, shifted(k, t, ed.fps), f, m, int(round((k.out + t) * ed.fps)))
        cover = band_cover(read_gray(m), box)
        m.unlink(missing_ok=True)
        frames.append(f)
        report.append({"t": t, "file": f.name, "captionOverLayers": round(cover, 4)})
        if cover > COVER_WARN:
            media_tools.log(f"! {take} {t:.2f} s: a legenda (y {box['y']:.0f}) cai sobre a camada em {cover:.0%} da faixa")
    sheet(frames, times, box, words, brand_font(ed), targets[0])
    doc = {"schema": LAYOUT_SCHEMA, "version": 1, "edit": str(ed.path), "take": take, "caption": {**box, "text": words},
           "layers": len(k.layers or []), "frames": report,
           "warnings": [f"{r['t']:.2f} s: legenda sobre a camada ({r['captionOverLayers']:.0%})"
                        for r in report if r["captionOverLayers"] > COVER_WARN]}
    targets[1].write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    media_tools.log(f"{targets[0]}")
    return doc


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("edit", help="edit.json do vídeo")
    ap.add_argument("--take", required=True, help="id do trecho, por exemplo R3")
    ap.add_argument("--at", help="segundos desde o início do trecho, separados por vírgula (padrão: começo, meio, fim)")
    ap.add_argument("--caption", help="texto da legenda de teste (padrão: as 3 primeiras palavras do trecho)")
    ap.add_argument("--out", help="pasta das imagens (padrão: layout/<trecho> ao lado do edit.json)")
    a = ap.parse_args(argv)
    times = [float(x) for x in a.at.split(",")] if a.at else None
    try:
        doc = layout_test(a.edit, a.take, times, a.caption, Path(a.out) if a.out else None)
    except FileExistsError as e:
        print(f"layout_test: {e}", file=sys.stderr)
        return 2
    except (ValueError, FileNotFoundError) as e:
        print(f"layout_test: {e}", file=sys.stderr)
        return 1
    print(f"{len(doc['frames'])} quadros; {len(doc['warnings'])} aviso(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
