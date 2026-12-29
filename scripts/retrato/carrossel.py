"""The carousel: every kind of layer, transition, easing and size of the video that the page of the browser draws, and the SVG that becomes a PNG (steps 4 and 9)."""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

from .caderno import decode
from .tarefas import task

PHOTO, FILM, VOICE = (f"9b5190f0-3a19-49d9-bfb0-f28e395f8c0{n}" for n in (1, 2, 3))
MOVES = [{"frame": 0, "x": 60, "y": 80, "scale": 0.5, "opacity": 0}, {"frame": 10, "x": 90, "y": 160, "scale": 1, "opacity": 1, "easing": "ease-out"},
         {"frame": 20, "x": 180, "y": 260, "scale": 1.15, "opacity": 0.8, "easing": "ease-in-out"}, {"frame": 29, "x": 120, "y": 200, "scale": 1, "opacity": 1, "easing": "linear"}]


def still(x: float, y: float) -> list[dict]:
    return [{"frame": 0, "x": x, "y": y, "scale": 1, "opacity": 1}]


def layer(number: int, kind: str, end: int, width: int, height: int, keys: list[dict], **extra) -> dict:
    return {"id": f"5b1d7a52-0000-4000-8000-{number:012d}", "name": f"{kind} {number}", "kind": kind, "startFrame": 0, "endFrame": end, "width": width, "height": height,
            "fill": "#ffffff", "radius": 0, "fontSize": 80, "sourceStartFrame": 0, "keys": keys, **extra}


def scene(number: int, colour: str, layers: list[dict], transition: str = "cut", frames: int = 0, length: int = 30) -> dict:
    return {"id": f"a774c055-614f-4c61-ab40-939ef6eb29{number:02d}", "name": f"Cena {number}", "durationFrames": length, "background": colour, "layers": layers,
            "transition": transition, "transitionFrames": frames}


def document(version: int, frames: int, **extra) -> dict:
    return {"contract": "clipforge.motion-document", "version": version, "durationFrames": frames, "background": "#101418", "layers": [], **extra}


def texts() -> list[dict]:
    return [layer(1, "text", 30, 900, 420, MOVES, text="Título que *quebra* em linhas\ncom acento: ação", fill="#f8fafc", anchorX=0.5, anchorY=0.5),
            layer(2, "text", 30, 900, 200, still(90, 700), text="Exo 2 ao centro", fontFamily="Exo 2", fontWeight=800, fontSize=96, align="center", letterSpacing=6, fill="#19c37d"),
            layer(3, "text", 30, 900, 200, still(90, 860), text="Urbanist à direita", fontFamily="Urbanist", fontWeight=300, fontSize=72, align="right", letterSpacing=-2, fill="#ffd166"),
            layer(4, "text", 12, 400, 100, still(90, 980), text="some antes", fontSize=40)]


def boxes() -> list[dict]:
    return [layer(1, "shape", 30, 420, 260, MOVES, fill="#2563eb", radius=60, strokeWidth=14, strokeColor="#ffffff", anchorX=1, anchorY=0),
            layer(2, "shape", 30, 300, 120, still(640, 120), fill="#e11d48"),
            layer(3, "pill", 30, 860, 200, still(100, 640), text="PÍLULA", fill="#19c37d", color="#04130c", radius=999, fontSize=72, align="center", letterSpacing=4),
            layer(4, "pill", 30, 860, 300, still(100, 840), text="pílula larga que passa para a segunda linha sozinha", fill="#334155", radius=30, fontSize=48, align="left", padding=44,
                  strokeWidth=6, strokeColor="#ffd166", fontFamily="Exo 2"),
            layer(5, "pill", 30, 860, 120, still(100, 1130), text="direita", fill="#0f172a", radius=20, fontSize=40, align="right")]


def media() -> list[dict]:
    return [layer(1, "image", 30, 480, 600, MOVES, assetId=PHOTO, radius=48, anchorX=0.5, anchorY=1),
            layer(2, "video", 30, 820, 460, still(130, 820), assetId=FILM, radius=24, sourceStartFrame=8),
            layer(3, "image", 30, 300, 120, still(690, 100), assetId=PHOTO)]


DOCUMENTS = {
    "v1": (document(1, 30, layers=[*boxes()[:2], *texts()[:2]]), "0,5,15,29"),
    "textos": (document(2, 30, scenes=[scene(1, "#101418", texts())]), "0,5,11,15,29"),
    "caixas": (document(2, 30, scenes=[scene(1, "#f1f5f9", boxes())]), "0,5,15,29"),
    "arquivos": (document(2, 30, scenes=[scene(1, "#1f2937", media())]), "0,5,15,29"),
    "passagens": (document(2, 90, width=1080, height=1350, scenes=[scene(1, "#101418", texts()), scene(2, "#f1f5f9", boxes(), "fade", 10), scene(3, "#1f2937", media(), "slide", 12)]),
                  "29,30,34,39,60,66,71"),
    "quadrado": (document(2, 30, width=1080, height=1080, scenes=[scene(1, "#101418", [*boxes()[2:4], *texts()[1:3]])]), "0,29"),
}


def draw(book, name: str, *what: str) -> Path:
    folder = book.folder_of(name)
    inputs = book.inputs / "carrossel"
    brands = book.code.file("brands")
    said = {"document": DOCUMENTS[name][0],
            "assets": [{"id": PHOTO, "kind": "image", "path": str(inputs / "foto.png")}, {"id": FILM, "kind": "video", "path": str(inputs / "video.mp4")},
                       {"id": VOICE, "kind": "audio", "path": str(inputs / "voz.wav")}],
            "fonts": [{"family": "Exo 2", "path": str(brands / "shiva-labs/fonts/Exo2-VF.ttf")}, {"family": "Urbanist", "path": str(brands / "irisac/fonts/Urbanist-VF.ttf")}]}
    (folder / "motion.json").write_text(json.dumps(said), encoding="utf-8")
    node(book, "motion.cjs", book.code.file("canvas.mjs"), folder / "motion.json", *(str(folder / w) if w in ("quadros", "cards", "video.mp4") else w for w in what))
    return folder


def node(book, program: str, *args) -> str:
    done = subprocess.run(["node", str(book.code.file(program)), *map(str, args)], capture_output=True, text=True, encoding="utf-8", env=dict(os.environ))
    if done.returncode:
        raise RuntimeError(f"{program} saiu com {done.returncode}:\n{done.stdout[-1500:]}\n{done.stderr[-1500:]}")
    return done.stdout


@task("carrossel/quadros", seconds=23, mib=700)
def frames(book) -> None:
    """cada tipo de camada, transição, curva, fonte e tamanho, em quadros PNG"""
    for name, (_, wanted) in DOCUMENTS.items():
        folder = draw(book, name, "quadros", "--frames", wanted)
        pictures(book, name, folder / "quadros")


def pictures(book, name: str, folder: Path) -> None:
    found = sorted(folder.glob("*.png"))
    book.text(f"{name}/arquivos", [p.name for p in found])
    for path in found:
        book.png(f"{name}/{path.stem}", path)


@task("carrossel/video", seconds=19, mib=1800)
def video(book) -> None:
    """o MP4 das três cenas com som, os cartões separados e um com a cor marcada"""
    DOCUMENTS["passagens"][0]["audio"] = {"assetId": VOICE, "startFrame": 6, "endFrame": 81, "sourceStartFrame": 3, "volume": 0.5, "fadeInFrames": 6, "fadeOutFrames": 9}
    folder = draw(book, "passagens", "video.mp4", "--cards", "cards")
    book.video("mp4", folder / "video.mp4", keep=(35,))
    DOCUMENTS["quadrado"][0]["color"] = "bt709"
    book.video("mp4 bt709 mudo", draw(book, "quadrado", "video.mp4") / "video.mp4")
    sound = subprocess.run(["ffmpeg", "-v", "error", "-i", str(folder / "video.mp4"), "-map", "0:a", "-f", "md5", "-"], capture_output=True, text=True, check=True).stdout
    book.text("mp4/som", sound)
    cards = sorted((folder / "cards").iterdir())
    book.text("cartoes/arquivos", [p.name for p in cards])
    for path in cards:
        if path.suffix == ".mp4":
            book.video(f"cartoes/{path.stem}", path)
        else:
            book.png(f"cartoes/{path.stem}", path)


@task("carrossel/svg", seconds=6, mib=600)
def svg(book) -> None:
    """o SVG que vira PNG, no tamanho dele e com o lado pedido"""
    folder = book.folder_of("svg")
    for name, side in (("selo", None), ("selo", 700), ("sem-medida", None), ("sem-medida", 300)):
        out = folder / f"{name}-{side or 'seu'}.png"
        node(book, "svg.cjs", book.inputs / "carrossel" / f"{name}.svg", out, *([side] if side else []))
        book.image(out.stem, decode(out, "rgba")[0])


@task("carrossel/recusas", seconds=5, mib=400)
def refusals(book) -> None:
    """o que os programas respondem a uma entrada errada"""
    folder = book.folder_of("recusas")
    plain, canvas = document(2, 30, scenes=[scene(1, "#000000", texts()[1:2])]), book.code.file("canvas.mjs")

    def answer(name: str, program: str, *args) -> None:
        done = subprocess.run(["node", str(book.code.file(program)), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
        said = (done.stdout + done.stderr).strip().split("\n")[0]
        book.text(name, {"saiu": done.returncode, "disse": re.sub(r"\b[\w-]+\.cjs\b", "<programa>", said)})
    answer("sem argumentos", "motion.cjs")
    answer("svg sem argumentos", "svg.cjs")
    (folder / "ruim.svg").write_text("<p>isto não é um desenho</p>", encoding="utf-8")
    answer("svg que não é svg", "svg.cjs", folder / "ruim.svg", folder / "ruim.png")
    for name, changed, frame in (("cor que não existe", {"color": "p3"}, 0), ("fonte que não veio", {}, 0), ("quadro fora", {"scenes": []}, 30)):
        (folder / "motion.json").write_text(json.dumps({"document": plain | changed, "assets": [], "fonts": []}), encoding="utf-8")
        answer(name, "motion.cjs", canvas, folder / "motion.json", folder / "x", "--frames", frame)
